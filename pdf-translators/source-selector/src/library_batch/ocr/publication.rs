use super::*;
use crate::markdown::{adjacent::path_value, publication::escape, render::uri};

const DOCUMENTS: &str = "SELECT id,path,sha,page_count FROM documents WHERE sha IS NOT NULL AND (?1 OR error IS NULL) ORDER BY id";
type Document = (i64, Vec<u8>, String, u32);

fn documents(db: &Connection, include_partial: bool) -> Result<Vec<Document>> {
    let mut stmt = db.prepare(DOCUMENTS)?;
    Ok(stmt
        .query_map([include_partial], |r| {
            Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))
        })?
        .collect::<rusqlite::Result<_>>()?)
}
fn markdown(db: &Connection, id: i64, rel: &Path, sha: &str, pages: u32) -> Result<(String, bool)> {
    let mut stmt =
        db.prepare("SELECT number,status,engine,text FROM pages WHERE doc=? ORDER BY number")?;
    let rows = stmt
        .query_map([id], |r| {
            Ok((
                r.get::<_, u32>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, Option<String>>(2)?,
                r.get::<_, Option<String>>(3)?,
            ))
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    if !rows.iter().map(|row| row.0).eq(1..=pages) {
        return Err(invalid("incomplete OCR page inventory"));
    }
    let complete = rows
        .iter()
        .all(|row| matches!(row.1.as_str(), "text" | "blank"))
        && rows.iter().any(|row| row.1 == "text");
    let provenance: Vec<_> = rows
        .iter()
        .map(|(page, status, engine, _)| json!({"page":page,"status":status,"engine":engine}))
        .collect();
    let mut md = format!(
        "---\ngenerator: \"rpg-library-batch\"\nsource_path: {}\nsource_sha256: \"{sha}\"\npdf_pages: {pages}\nocr_complete: {complete}\nocr_pages: {}\n---\n\n[Source PDF]({})\n",
        path_value(rel),
        json!(provenance),
        uri(Path::new(
            rel.file_name().ok_or_else(|| invalid("invalid PDF path"))?
        ))
    );
    for (number, status, _, text) in rows {
        let body = match text {
            Some(text) => text,
            None if status == "blank" => String::new(),
            None => format!("OCR unresolved for this page ({status})."),
        };
        md.push_str(&format!(
            "\n## PDF page {number}\n\n<pre>\n{}</pre>\n",
            escape(&body)
        ));
    }
    Ok((md, complete))
}
pub(super) fn refresh(db: &Connection, recovery: &Path) -> Result<()> {
    for (id, path, sha, pages) in documents(db, true)? {
        let rel = Path::new(OsStr::from_bytes(&path));
        let (mut md, _) = markdown(db, id, rel, &sha, pages)?;
        let root = recovery_root(db)?;
        let source = uri(&root.join(rel));
        let sibling = uri(Path::new(rel.file_name().unwrap()));
        md = md.replacen(
            &format!("[Source PDF]({sibling})"),
            &format!("[Source PDF]({source})"),
            1,
        );
        crate::markdown::atomic_write(
            &recovery.join("markdown").join(format!("{id}.md")),
            md.as_bytes(),
        )?;
    }
    Ok(())
}
pub(super) fn import(state: &Path, recovery: &Path) -> Result<Value> {
    let _lock = recovery_lock(recovery)?;
    let db = open(recovery, false)?;
    let mut batch = Batch::resume(state)?;
    if !batch.share_online()? {
        return Err(invalid("batch library unavailable"));
    }
    bind(&db, state, &batch.root)?;
    let mut imported = 0;
    let mut errors = vec![];
    for (id, path, sha, pages) in documents(&db, false)? {
        let rel = Path::new(OsStr::from_bytes(&path));
        let (md, complete) = markdown(&db, id, rel, &sha, pages)?;
        if !complete {
            continue;
        }
        let outcome = (|| -> Result<bool> {
            let row: Option<(
                i64,
                String,
                String,
                Option<String>,
                Option<String>,
                Option<String>,
            )> = batch
                .db
                .query_row(
                    "SELECT id,stage,status,error,md_hash,source_hash FROM docs WHERE path=?",
                    [&path],
                    |r| {
                        Ok((
                            r.get(0)?,
                            r.get(1)?,
                            r.get(2)?,
                            r.get(3)?,
                            r.get(4)?,
                            r.get(5)?,
                        ))
                    },
                )
                .optional()?;
            let Some((batch_id, stage, state, error, md_hash, batch_sha)) = row else {
                return Err(invalid("PDF is missing from the batch"));
            };
            let source = crate::inventory::checked_path(&batch.root, rel)?;
            if crate::grouping::hash_source(&source)? != sha {
                return Err(invalid("PDF changed since OCR"));
            }
            let dir = batch.directory(rel)?;
            let target = Path::new(rel.file_name().unwrap()).with_extension("md");
            let expected = digest(md.as_bytes());
            if md_hash.as_deref() == Some(&expected) {
                if batch_sha.as_deref() != Some(&sha)
                    || dir.hash(&target)?.as_deref() != Some(&expected)
                {
                    return Err(invalid(
                        "completed OCR publication no longer matches its receipt",
                    ));
                }
                db.execute("UPDATE documents SET imported=1 WHERE id=?", [id])?;
                return Ok(false);
            }
            if stage != "markdown" || state != "failed" || error.as_deref() != Some(NEEDS_OCR) {
                return Err(invalid(
                    "batch row no longer has the original OCR exception",
                ));
            }
            let intent: Option<String> = batch
                .db
                .query_row("SELECT plan FROM intents WHERE doc=?", [batch_id], |r| {
                    r.get(0)
                })
                .optional()?;
            if let Some(raw) = intent {
                let plan: crate::markdown::adjacent::FilePlan = serde_json::from_str(&raw)?;
                if plan.target != target
                    || plan.after != expected
                    || batch_sha.as_deref() != Some(&sha)
                {
                    return Err(invalid(
                        "interrupted publication belongs to another OCR generation",
                    ));
                }
                batch.recover(batch_id, rel)?;
            } else {
                if dir.hash(&target)?.is_some() {
                    return Err(invalid(
                        "existing Markdown has no matching publication intent",
                    ));
                }
                batch.publish(
                    batch_id,
                    rel,
                    super::super::markdown::Markdown::Extracted {
                        bytes: md.into_bytes(),
                        source_hash: sha,
                    },
                )?;
            }
            db.execute("UPDATE documents SET imported=1 WHERE id=?", [id])?;
            Ok(true)
        })();
        match outcome {
            Ok(true) => imported += 1,
            Ok(false) => {}
            Err(error) => {
                errors.push(json!({"document":path_value(rel),"error":error.to_string()}))
            }
        }
    }
    Ok(json!({"imported":imported,"errors":errors}))
}
