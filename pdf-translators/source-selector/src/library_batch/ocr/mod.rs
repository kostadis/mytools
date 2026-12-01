use super::*;
use clap::{Subcommand, ValueEnum};
use rusqlite::OptionalExtension;
use serde_json::{Value, json};
use std::{
    ffi::OsStr,
    io::Read,
    num::NonZeroUsize,
    process::{Command as Process, Stdio},
    time::Duration,
};

mod fallback;
mod publication;

const NEEDS_OCR: &str = "PDF needs OCR: no native text";
const INDRA_ARGS: &[&str] = &[
    "--mode",
    "ocr",
    "--keep-furniture",
    "--cores",
    "2",
    "--format",
    "json",
];

#[derive(Clone, Copy, ValueEnum)]
pub enum Resolution {
    Blank,
    MissedText,
    RetryLocal,
}
#[derive(Subcommand)]
pub enum Command {
    Prepare {
        #[arg(long)]
        state: PathBuf,
        #[arg(long)]
        recovery: PathBuf,
        #[arg(long, default_value = "2")]
        workers: NonZeroUsize,
        #[arg(long)]
        document: Option<PathBuf>,
    },
    Status {
        #[arg(long)]
        recovery: PathBuf,
    },
    Resolve {
        #[arg(long)]
        recovery: PathBuf,
        #[arg(long)]
        document: PathBuf,
        #[arg(long)]
        page: u32,
        #[arg(long = "as")]
        resolution: Resolution,
    },
    Fallback {
        #[arg(long)]
        recovery: PathBuf,
        #[arg(long)]
        max_paid_pages: NonZeroUsize,
    },
    Import {
        #[arg(long)]
        state: PathBuf,
        #[arg(long)]
        recovery: PathBuf,
    },
}

pub fn execute(command: &Command) -> Result<Value> {
    match command {
        Command::Prepare {
            state,
            recovery,
            workers,
            document,
        } => prepare(state, recovery, workers.get(), document.as_deref()),
        Command::Status { recovery } => status(&open(recovery, true)?, recovery),
        Command::Resolve {
            recovery,
            document,
            page,
            resolution,
        } => {
            let _lock = recovery_lock(recovery)?;
            let db = open(recovery, false)?;
            let root = recovery_root(&db)?;
            let hash =
                crate::grouping::hash_source(&crate::inventory::checked_path(&root, document)?)?;
            let (next, eligible) = match resolution {
                Resolution::Blank => ("blank", "'ambiguous','paid_empty'"),
                Resolution::MissedText => ("missed_text", "'ambiguous','indra_error'"),
                Resolution::RetryLocal => ("pending", "'indra_error'"),
            };
            if db.execute(&format!("UPDATE pages SET status=?,engine='operator',error=NULL WHERE number=? AND status IN ({eligible}) AND doc IN (SELECT id FROM documents WHERE path=? AND sha=?)"),
                params![next,page,document.as_os_str().as_bytes(),hash])? != 1 {
                return Err(invalid("page is stale, missing, or no longer ambiguous"));
            }
            publication::refresh(&db, recovery)?;
            status(&db, recovery)
        }
        Command::Fallback {
            recovery,
            max_paid_pages,
        } => fallback::run(recovery, max_paid_pages.get()),
        Command::Import { state, recovery } => publication::import(state, recovery),
    }
}

fn recovery_lock(recovery: &Path) -> Result<File> {
    if fs::symlink_metadata(recovery)?.file_type().is_symlink() {
        return Err(invalid("recovery directory is a symlink"));
    }
    for name in [
        "ocr.sqlite",
        "ocr.sqlite-wal",
        "ocr.sqlite-shm",
        "ocr.sqlite-journal",
        "ocr.lock",
        "markdown",
        "previews",
    ] {
        let path = recovery.join(name);
        if let Ok(meta) = fs::symlink_metadata(&path) {
            let directory = matches!(name, "markdown" | "previews");
            if (directory && !meta.is_dir())
                || (!directory && (!meta.is_file() || meta.nlink() != 1))
            {
                return Err(invalid(format!("unsafe recovery path: {}", path.display())));
            }
        }
    }
    crate::markdown::validate_output(recovery)?;
    crate::markdown::lock(recovery, "ocr.lock")
}
fn open(recovery: &Path, read_only: bool) -> Result<Connection> {
    let flags = if read_only {
        OpenFlags::SQLITE_OPEN_READ_ONLY
    } else {
        OpenFlags::SQLITE_OPEN_READ_WRITE
    };
    let db = Connection::open_with_flags(recovery.join("ocr.sqlite"), flags)?;
    db.busy_timeout(Duration::from_secs(10))?;
    Ok(db)
}
fn recovery_root(db: &Connection) -> Result<PathBuf> {
    let root: Vec<u8> = db.query_row("SELECT root FROM binding", [], |r| r.get(0))?;
    Ok(PathBuf::from(OsStr::from_bytes(&root)))
}
fn bind(db: &Connection, state: &Path, root: &Path) -> Result<()> {
    let meta = fs::metadata(state)?;
    let id = format!("{}:{}", meta.dev(), meta.ino());
    let saved: Option<(String, Vec<u8>)> = db
        .query_row("SELECT state_id,root FROM binding", [], |r| {
            Ok((r.get(0)?, r.get(1)?))
        })
        .optional()?;
    if let Some((saved_id, saved_root)) = saved {
        if saved_id != id || saved_root != root.as_os_str().as_bytes() {
            return Err(invalid("recovery is bound to another batch"));
        }
    } else {
        db.execute(
            "INSERT INTO binding VALUES(?,?)",
            params![id, root.as_os_str().as_bytes()],
        )?;
    }
    Ok(())
}
fn status(db: &Connection, recovery: &Path) -> Result<Value> {
    let mut counts = serde_json::Map::new();
    let mut stmt =
        db.prepare("SELECT status,count(*) FROM pages GROUP BY status ORDER BY status")?;
    for row in stmt.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, i64>(1)?)))? {
        let (key, count) = row?;
        counts.insert(key, json!(count));
    }
    let mut stmt=db.prepare("SELECT d.id,d.path,p.number,p.status,p.error FROM pages p JOIN documents d ON d.id=p.doc WHERE p.status NOT IN ('text','blank','pending') ORDER BY d.id,p.number")?;
    let review=stmt.query_map([],|r|{
        let id:i64=r.get(0)?;
        let path:Vec<u8>=r.get(1)?;
        let page:u32=r.get(2)?;
        let preview=recovery.join("previews").join(format!("{id}-{page}.png"));
        Ok(json!({"document":crate::markdown::adjacent::path_value(Path::new(OsStr::from_bytes(&path))),"page":page,"status":r.get::<_,String>(3)?,"error":r.get::<_,Option<String>>(4)?,"preview":preview.is_file().then_some(preview)}))
    })?.collect::<rusqlite::Result<Vec<_>>>()?;
    let (documents,complete,failed,promoted):(i64,i64,i64,i64)=db.query_row(
        "SELECT count(*),count(*) FILTER(WHERE page_count>0 AND error IS NULL AND NOT EXISTS(SELECT 1 FROM pages WHERE doc=d.id AND status NOT IN ('text','blank')) AND EXISTS(SELECT 1 FROM pages WHERE doc=d.id AND status='text')),count(error),count(*) FILTER(WHERE imported=1) FROM documents d",[],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?)))?;
    let mut stmt =
        db.prepare("SELECT path,error FROM documents WHERE error IS NOT NULL ORDER BY id")?;
    let errors=stmt.query_map([],|r| {
        let path:Vec<u8>=r.get(0)?;
        Ok(json!({"document":crate::markdown::adjacent::path_value(Path::new(OsStr::from_bytes(&path))),"error":r.get::<_,String>(1)?}))
    })?.collect::<rusqlite::Result<Vec<_>>>()?;
    Ok(
        json!({"documents":documents,"complete":complete,"document_errors":failed,"imported":promoted,"pages":counts,"review":review,"errors":errors}),
    )
}

fn prepare(
    state: &Path,
    recovery: &Path,
    workers: usize,
    document: Option<&Path>,
) -> Result<Value> {
    let batch = Connection::open_with_flags(state, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    let (root, frozen): (Vec<u8>, bool) =
        batch.query_row("SELECT root,frozen FROM batch", [], |r| {
            Ok((r.get(0)?, r.get(1)?))
        })?;
    let root = PathBuf::from(OsStr::from_bytes(&root));
    if !frozen {
        return Err(invalid("batch inventory is still open"));
    }
    if recovery.starts_with(&root) {
        return Err(invalid(
            "OCR recovery needs local storage outside the library",
        ));
    }
    fs::create_dir_all(recovery)?;
    let recovery = &recovery.canonicalize()?;
    if recovery.starts_with(&root) || is_share(&mount(recovery)?) {
        return Err(invalid(
            "OCR recovery needs local storage outside the library",
        ));
    }
    let _lock = recovery_lock(recovery)?;
    let mut db = Connection::open(recovery.join("ocr.sqlite"))?;
    db.execute_batch("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;
        CREATE TABLE IF NOT EXISTS binding(state_id TEXT NOT NULL, root BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,path BLOB NOT NULL UNIQUE,sha TEXT,engine TEXT,page_count INTEGER,error TEXT,imported INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS pages(doc INTEGER NOT NULL,number INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',engine TEXT,text TEXT,error TEXT,paid_input_sha TEXT,PRIMARY KEY(doc,number));")?;
    bind(&db, state, &root)?;
    let version = checked(
        Process::new("indra-ocr").arg("--version"),
        15,
        "Indra version",
    )?;
    let model_dir = std::env::var_os("INDRA_OCR_MODEL_DIR");
    let model_identity = if let Some(directory) = model_dir.filter(|v| !v.is_empty()) {
        let path = PathBuf::from(directory);
        let stamps = ["det.onnx", "rec.onnx", "order.onnx", "meta.json"]
            .map(|name| crate::inventory::fingerprint(&path.join(name)).ok());
        crate::digest_json(&(crate::markdown::adjacent::path_value(&path), stamps))
    } else {
        "default-model".into()
    };
    let engine = format!(
        "{} {} {model_identity}",
        String::from_utf8_lossy(&version).trim(),
        INDRA_ARGS.join(" ")
    );
    let mut stmt = batch.prepare(
        "SELECT path FROM docs WHERE stage='markdown' AND status='failed' AND error=? ORDER BY id",
    )?;
    let candidates = stmt
        .query_map([NEEDS_OCR], |r| r.get::<_, Vec<u8>>(0))?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    let tx = db.transaction()?;
    for path in candidates {
        tx.execute("INSERT OR IGNORE INTO documents(path) VALUES(?)", [path])?;
    }
    tx.commit()?;
    let mut stmt = db.prepare(
        "SELECT id,path FROM documents WHERE imported=0 AND (?1 IS NULL OR path=?1) ORDER BY id",
    )?;
    let jobs = stmt
        .query_map([document.map(|p| p.as_os_str().as_bytes())], |r| {
            Ok((r.get::<_, i64>(0)?, r.get::<_, Vec<u8>>(1)?))
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    if document.is_some() && jobs.is_empty() {
        return Err(invalid("no pending OCR candidate matches that path"));
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|scope| -> Result<()> {
        let mut children = Vec::new();
        for _ in 0..workers.min(jobs.len()) {
            let (next, jobs, root, engine) = (&next, &jobs, &root, &engine);
            children.push(scope.spawn(move || -> Result<()> {
                let db = open(recovery, false)?;
                while let Some((id, path)) =
                    jobs.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed))
                {
                    let rel = Path::new(OsStr::from_bytes(path));
                    if let Err(error) = prepare_document(&db, recovery, root, *id, rel, engine) {
                        db.execute(
                            "UPDATE documents SET error=? WHERE id=?",
                            params![error.to_string(), id],
                        )?;
                        eprintln!("OCR {}: {error}", rel.display());
                    }
                }
                Ok(())
            }));
        }
        for child in children {
            child.join().map_err(|_| invalid("OCR worker panicked"))??;
        }
        Ok(())
    })?;
    publication::refresh(&db, recovery)?;
    status(&db, recovery)
}

fn capture(command: &mut Process, seconds: u32) -> Result<(bool, Vec<u8>, String)> {
    let mut out = tempfile::tempfile()?;
    let mut err = tempfile::tempfile()?;
    let limit = 8 * 1024 * 1024;
    let mut wrapper = Process::new("timeout");
    wrapper
        .args(["--kill-after=5", &seconds.to_string()])
        .arg(command.get_program())
        .args(command.get_args());
    wrapper
        .env("LC_ALL", "C")
        .stdin(Stdio::null())
        .stdout(out.try_clone()?)
        .stderr(err.try_clone()?);
    let status = wrapper.status()?;
    if matches!(status.code(), Some(124 | 125 | 126 | 127 | 137)) || status.code().is_none() {
        return Err(invalid(format!(
            "OCR subprocess unavailable, interrupted, or timed out: {status}"
        )));
    }
    use std::io::{Seek, SeekFrom};
    out.seek(SeekFrom::Start(0))?;
    err.seek(SeekFrom::Start(0))?;
    let mut stdout = vec![];
    out.take(limit + 1).read_to_end(&mut stdout)?;
    if stdout.len() as u64 > limit {
        return Err(invalid("OCR subprocess output exceeded limit"));
    }
    let mut stderr = vec![];
    err.take(2048).read_to_end(&mut stderr)?;
    Ok((
        status.success(),
        stdout,
        String::from_utf8_lossy(&stderr).trim().to_owned(),
    ))
}
fn checked(command: &mut Process, seconds: u32, step: &str) -> Result<Vec<u8>> {
    let (ok, stdout, stderr) = capture(command, seconds)?;
    if !ok {
        return Err(invalid(format!("{step}: {stderr}")));
    }
    Ok(stdout)
}
fn split_page(pdf: &Path, page: u32, temp: &Path) -> Result<PathBuf> {
    let n = page.to_string();
    checked(
        Process::new("pdfseparate")
            .args(["-f", &n, "-l", &n])
            .arg(pdf)
            .arg(temp.join("page-%d.pdf")),
        60,
        "split PDF page",
    )?;
    Ok(temp.join(format!("page-{page}.pdf")))
}
fn snapshot(root: &Path, rel: &Path, temp: &Path) -> Result<(PathBuf, String)> {
    let original = crate::inventory::checked_path(root, rel)?;
    let pdf = temp.join("source.pdf");
    fs::copy(&original, &pdf)?;
    let sha = crate::grouping::hash_source(&pdf)?;
    Ok((pdf, sha))
}
fn prepare_document(
    db: &Connection,
    recovery: &Path,
    root: &Path,
    id: i64,
    rel: &Path,
    engine: &str,
) -> Result<()> {
    let temp = tempfile::tempdir()?;
    let (pdf, sha) = snapshot(root, rel, temp.path())?;
    let previous: (Option<String>, Option<String>, Option<u32>) = db.query_row(
        "SELECT sha,engine,page_count FROM documents WHERE id=?",
        [id],
        |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
    )?;
    let pages = if let (Some(old_sha), Some(old_engine), Some(pages)) = previous {
        if old_sha != sha || old_engine != engine {
            return Err(invalid("source or OCR settings changed since checkpoint"));
        }
        pages
    } else {
        let info = checked(Process::new("pdfinfo").arg(&pdf), 30, "read PDF page count")?;
        let pages: u32 = String::from_utf8_lossy(&info)
            .lines()
            .find_map(|l| l.strip_prefix("Pages:")?.trim().parse().ok())
            .filter(|n| *n > 0)
            .ok_or_else(|| invalid("missing page count"))?;
        let tx = db.unchecked_transaction()?;
        tx.execute(
            "UPDATE documents SET sha=?,engine=?,page_count=? WHERE id=?",
            params![sha, engine, pages, id],
        )?;
        for page in 1..=pages {
            tx.execute(
                "INSERT INTO pages(doc,number) VALUES(?,?)",
                params![id, page],
            )?;
        }
        tx.commit()?;
        pages
    };
    for page in 1..=pages {
        let state: String = db.query_row(
            "SELECT status FROM pages WHERE doc=? AND number=?",
            params![id, page],
            |r| r.get(0),
        )?;
        if state != "pending" {
            continue;
        }
        let temp = tempfile::tempdir()?;
        let single = split_page(&pdf, page, temp.path())?;
        let (ok, stdout, stderr) =
            capture(Process::new("indra-ocr").arg(&single).args(INDRA_ARGS), 180)?;
        let mut lines = stdout.split(|b| *b == b'\n').filter(|l| !l.is_empty());
        let result = lines
            .next()
            .and_then(|l| serde_json::from_slice::<Value>(l).ok())
            .filter(|r| ok && r["page"] == 0 && lines.next().is_none())
            .ok_or_else(|| invalid(format!("Invalid Indra response for page {page}: {stderr}")))?;
        let (state, text, error) = if result["source"] == "error" {
            (
                "indra_error",
                None,
                result["note"].as_str().or(Some("Indra page error")),
            )
        } else {
            let text = result["markdown"]
                .as_str()
                .ok_or_else(|| invalid("missing Indra Markdown"))?;
            if !text.trim().is_empty() {
                ("text", Some(text), None)
            } else {
                let preview = recovery.join("previews");
                fs::create_dir_all(&preview)?;
                checked(
                    Process::new("pdftoppm")
                        .args(["-singlefile", "-scale-to", "1000", "-png"])
                        .arg(single)
                        .arg(temp.path().join("preview")),
                    30,
                    "render OCR preview",
                )?;
                crate::markdown::atomic_write(
                    &preview.join(format!("{id}-{page}.png")),
                    &fs::read(temp.path().join("preview.png"))?,
                )?;
                ("ambiguous", None, None)
            }
        };
        db.execute(
            "UPDATE pages SET status=?,engine=?,text=?,error=? WHERE doc=? AND number=?",
            params![state, engine, text, error, id, page],
        )?;
    }
    db.execute("UPDATE documents SET error=NULL WHERE id=?", [id])?;
    Ok(())
}
