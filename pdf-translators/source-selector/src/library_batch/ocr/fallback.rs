use super::*;

pub(super) fn run(recovery: &Path, limit: usize) -> Result<Value> {
    let _lock = recovery_lock(recovery)?;
    let db = open(recovery, false)?;
    let root = recovery_root(&db)?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS paid_responses(doc INTEGER NOT NULL,number INTEGER NOT NULL,raw BLOB NOT NULL,PRIMARY KEY(doc,number));")?;
    let mut saved=db.prepare("SELECT p.doc,p.number FROM pages p JOIN paid_responses r ON p.doc=r.doc AND p.number=r.number WHERE p.status='paid_unknown'")?;
    let pending = saved
        .query_map([], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, u32>(1)?)))?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    for (id, page) in pending {
        accept_saved(&db, id, page)?;
    }
    let mut stmt=db.prepare("SELECT d.id,d.path,d.sha,p.number FROM documents d JOIN pages p ON d.id=p.doc WHERE d.error IS NULL AND p.status='missed_text' ORDER BY d.id,p.number LIMIT ?")?;
    let jobs = stmt
        .query_map([i64::try_from(limit).unwrap_or(i64::MAX)], |r| {
            Ok((
                r.get::<_, i64>(0)?,
                r.get::<_, Vec<u8>>(1)?,
                r.get::<_, String>(2)?,
                r.get::<_, u32>(3)?,
            ))
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("../lib/ocr_mistral_page.py");
    if !jobs.is_empty() {
        checked(
            Process::new("python3")
                .arg("-B")
                .arg(&script)
                .arg("--check"),
            15,
            "validate Mistral setup",
        )?;
    }
    let mut attempts = 0;
    let mut source: Option<(i64, tempfile::TempDir, PathBuf)> = None;
    for (id, path, sha, page) in jobs {
        let rel = Path::new(OsStr::from_bytes(&path));
        if source.as_ref().is_none_or(|item| item.0 != id) {
            let temp = tempfile::tempdir()?;
            let (pdf, fingerprint) = snapshot(&root, rel, temp.path())?;
            if fingerprint != sha {
                return Err(invalid(format!("PDF changed since OCR: {}", rel.display())));
            }
            source = Some((id, temp, pdf));
        }
        let (_, _, pdf) = source.as_ref().unwrap();
        let temp = tempfile::tempdir()?;
        let single = split_page(pdf, page, temp.path())?;
        let page_hash = crate::grouping::hash_source(&single)?;
        db.execute("UPDATE pages SET paid_input_sha=?,status='paid_unknown',engine='mistral-ocr-latest',error='Paid request started. Verify provider outcome before retrying.' WHERE doc=? AND number=?",params![page_hash,id,page])?;
        attempts += 1;
        let request = checked(
            Process::new("python3")
                .arg("-B")
                .arg(&script)
                .arg(&single)
                .arg(recovery.join("ocr.sqlite"))
                .arg(id.to_string())
                .arg(page.to_string()),
            150,
            "Mistral OCR",
        );
        if !accept_saved(&db, id, page)? {
            let error = request
                .err()
                .map(|e| e.to_string())
                .unwrap_or_else(|| "Paid request returned without storing a response".into());
            db.execute(
                "UPDATE pages SET error=? WHERE doc=? AND number=?",
                params![error, id, page],
            )?;
            break;
        }
    }
    publication::refresh(&db, recovery)?;
    let mut value = status(&db, recovery)?;
    value["paid_attempts"] = json!(attempts);
    Ok(value)
}

fn accept_saved(db: &Connection, id: i64, page: u32) -> Result<bool> {
    let raw: Option<Vec<u8>> = db
        .query_row(
            "SELECT raw FROM paid_responses WHERE doc=? AND number=?",
            params![id, page],
            |r| r.get(0),
        )
        .optional()?;
    let Some(raw) = raw else { return Ok(false) };
    let response = serde_json::from_slice::<Value>(&raw).ok();
    let page_data = response
        .as_ref()
        .and_then(|r| r["pages"].as_array())
        .filter(|pages| {
            pages.len() == 1 && pages[0]["index"] == 0 && pages[0]["markdown"].is_string()
        })
        .map(|pages| &pages[0]);
    if let Some(page_data) = page_data {
        let text = ["header", "markdown", "footer"]
            .into_iter()
            .filter_map(|key| page_data[key].as_str())
            .filter(|s| !s.trim().is_empty())
            .collect::<Vec<_>>()
            .join("\n\n");
        let state = if text.is_empty() {
            "paid_empty"
        } else {
            "text"
        };
        db.execute(
            "UPDATE pages SET status=?,text=?,error=NULL WHERE doc=? AND number=?",
            params![state, text, id, page],
        )?;
    } else {
        db.execute("UPDATE pages SET status='paid_invalid',error='Mistral returned an invalid single-page response' WHERE doc=? AND number=?",params![id,page])?;
    }
    Ok(true)
}
