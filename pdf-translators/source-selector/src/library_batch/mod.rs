use crate::{Result, SelectionError, digest};
use rusqlite::{Connection, OpenFlags, params};
use std::{
    fs::{self, File},
    os::unix::{
        ffi::OsStrExt,
        fs::{DirBuilderExt, MetadataExt},
    },
    path::{Path, PathBuf},
};

mod formatting;
mod markdown;
mod models;
pub mod ocr;
pub mod scheduler;
pub struct Batch {
    pub(crate) db: Connection,
    pub(crate) root: PathBuf,
    identity: serde_json::Value,
    share: Option<String>,
    _lock: File,
}
fn invalid(message: impl Into<String>) -> SelectionError {
    SelectionError::Invalid(message.into())
}
fn mount(root: &Path) -> Result<String> {
    let out = std::process::Command::new("findmnt")
        .args(["-rn", "-o", "FSTYPE,SOURCE,FSROOT", "-T"])
        .arg(root)
        .output()?;
    if !out.status.success() {
        return Err(invalid("cannot identify filesystem"));
    }
    String::from_utf8(out.stdout).map_err(|e| invalid(e.to_string()))
}
fn is_share(mount: &str) -> bool {
    matches!(
        mount.split_whitespace().next(),
        Some("cifs" | "smb3" | "nfs" | "nfs4")
    )
}
fn root_lock(root: &Path) -> Result<File> {
    let directory =
        Path::new("/tmp").join(format!("rpg-library-locks-{}", unsafe { libc::geteuid() }));
    fs::DirBuilder::new()
        .mode(0o700)
        .recursive(true)
        .create(&directory)?;
    let meta = fs::symlink_metadata(&directory)?;
    if !meta.is_dir() || meta.uid() != unsafe { libc::geteuid() } || meta.mode() & 0o077 != 0 {
        return Err(invalid("insecure coordinator lock directory"));
    }
    let lock = File::options()
        .create(true)
        .truncate(false)
        .write(true)
        .open(directory.join(digest(root.as_os_str().as_bytes())))?;
    lock.try_lock()
        .map_err(|e| invalid(format!("library already locked: {e}")))?;
    Ok(lock)
}
fn inventory(db: &Connection, root: &Path, dir: &Path) -> Result<()> {
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let kind = entry.file_type()?;
        let path = entry.path();
        if kind.is_dir() {
            inventory(db, root, &path)?
        } else if kind.is_file()
            && path
                .extension()
                .is_some_and(|e| e.eq_ignore_ascii_case("pdf"))
        {
            let rel = path.strip_prefix(root).unwrap();
            db.execute(
                "INSERT INTO docs(path,target) VALUES(?,?)",
                params![
                    rel.as_os_str().as_bytes(),
                    rel.with_extension("md").as_os_str().as_bytes()
                ],
            )?;
        }
    }
    Ok(())
}
impl Batch {
    pub fn start(root: &Path, state: &Path) -> Result<Self> {
        let root = root.canonicalize()?;
        if root.starts_with("/mnt/winshare")
            && fs::metadata("/mnt/winshare")?.dev() == fs::metadata("/mnt")?.dev()
        {
            return Err(invalid("winshare is unmounted"));
        }
        let lock = root_lock(&root)?;
        let parent = state
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."))
            .canonicalize()?;
        if parent.starts_with(&root) || is_share(&mount(&parent)?) {
            return Err(invalid("batch database must live outside the library"));
        }
        let filesystem = mount(&root)?;
        let share = is_share(&filesystem).then_some(filesystem);
        let initial = tempfile::NamedTempFile::new_in(&parent)?;
        let db = Connection::open(initial.path())?;
        db.execute_batch("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;
        BEGIN; CREATE TABLE batch(root BLOB NOT NULL, identity TEXT NOT NULL, share TEXT, frozen INTEGER NOT NULL);
        CREATE TABLE docs(id INTEGER PRIMARY KEY,path BLOB NOT NULL UNIQUE,target BLOB NOT NULL,stage TEXT NOT NULL DEFAULT 'markdown',status TEXT NOT NULL DEFAULT 'ready',error TEXT, attempts INTEGER NOT NULL DEFAULT 0, provider TEXT,source_hash TEXT,md_hash TEXT,system TEXT, kind TEXT DEFAULT 'book');
        CREATE INDEX dispatch ON docs(status,stage,id); CREATE INDEX model_dispatch ON docs(status,stage,provider,id); CREATE INDEX destinations ON docs(target);
        CREATE TABLE intents(doc INTEGER NOT NULL, target BLOB NOT NULL, plan TEXT NOT NULL, PRIMARY KEY(doc,target));
        CREATE TABLE progress(name TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE stats(terminal INTEGER NOT NULL); INSERT INTO stats VALUES(0);
        CREATE TRIGGER terminal_update AFTER UPDATE OF status ON docs
        WHEN (NEW.status IN ('done','failed')) != (OLD.status IN ('done','failed'))
        BEGIN UPDATE stats SET terminal=terminal+(CASE WHEN NEW.status IN ('done','failed') THEN 1 ELSE -1 END); END;
        CREATE TABLE questions(id INTEGER PRIMARY KEY,doc INTEGER NOT NULL,task TEXT NOT NULL,provider TEXT NOT NULL,request TEXT NOT NULL,raw TEXT,labels TEXT);
        CREATE INDEX next_question ON questions(doc,labels,id);
        CREATE TABLE generations(doc INTEGER PRIMARY KEY, json BLOB NOT NULL,report BLOB NOT NULL);
        CREATE TABLE services(name TEXT PRIMARY KEY, after INTEGER NOT NULL, delay INTEGER NOT NULL,reason TEXT NOT NULL);
        COMMIT;")?;
        let identity = crate::inventory::root_identity(&root)?;
        db.execute(
            "INSERT INTO batch VALUES(?,?,?,0)",
            params![root.as_os_str().as_bytes(), identity.to_string(), share],
        )?;
        // Expose the state path only after its schema and resumable root
        // record are durable. A kill during the initial walk rolls back rows.
        db.close().map_err(|(_, error)| error)?;
        initial.persist_noclobber(state).map_err(|e| e.error)?;
        File::open(&parent)?.sync_all()?;
        let db = Connection::open_with_flags(state, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        let mut batch = Self {
            db,
            root,
            identity,
            share,
            _lock: lock,
        };
        batch.freeze()?;
        Ok(batch)
    }
    fn freeze(&mut self) -> Result<()> {
        if crate::inventory::root_identity(&self.root)? != self.identity {
            return Err(invalid("library identity changed"));
        }
        let tx = self.db.transaction()?;
        inventory(&tx, &self.root, &self.root)?;
        tx.execute("UPDATE docs SET status='failed',error='destination collision' WHERE target IN (SELECT target FROM docs GROUP BY target HAVING COUNT(*)>1)",[])?;
        tx.execute("UPDATE batch SET frozen=1", [])?;
        tx.commit()?;
        Ok(())
    }
    pub fn resume(state: &Path) -> Result<Self> {
        let db = Connection::open_with_flags(state, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        let (bytes, frozen, identity, share): (Vec<u8>, bool, String, Option<String>) = db
            .query_row("SELECT root,frozen,identity,share FROM batch", [], |r| {
                Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))
            })?;
        let root = PathBuf::from(std::ffi::OsStr::from_bytes(&bytes));
        let lock = root_lock(&root)?;
        let identity = serde_json::from_str(&identity)?;
        let mut batch = Self {
            db,
            root,
            identity,
            share,
            _lock: lock,
        };
        if !frozen && !batch.share_online()? {
            return Err(invalid("library unavailable during unfinished inventory"));
        }
        if !frozen {
            batch.freeze()?
        }
        batch
            .db
            .execute("UPDATE docs SET status='ready' WHERE status='running'", [])?;
        Ok(batch)
    }
    fn share_online(&mut self) -> Result<bool> {
        let Ok(current) = crate::inventory::root_identity(&self.root) else {
            return Ok(false);
        };
        if current == self.identity {
            return Ok(true);
        }
        if let Some(expected) = &self.share
            && mount(&self.root).ok().as_ref() == Some(expected)
        {
            self.db
                .execute("UPDATE batch SET identity=?", [current.to_string()])?;
            self.identity = current;
            return Ok(true);
        }
        Ok(false)
    }
    pub fn total(&self) -> Result<i64> {
        Ok(self
            .db
            .query_row("SELECT count(*) FROM docs", [], |r| r.get(0))?)
    }
}
