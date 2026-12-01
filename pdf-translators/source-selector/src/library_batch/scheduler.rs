use super::{
    markdown::{self, Markdown},
    *,
};
use crate::markdown::adjacent::{ControlDirectory, FilePlan};
use rusqlite::OptionalExtension;
use serde_json::{Value, json};
use std::{ffi::OsStr, sync::mpsc, thread, time::Duration};

pub fn status(db: &Connection) -> Result<Value> {
    let mut counts = serde_json::Map::new();
    let mut stmt = db.prepare("SELECT stage,status,count(*) FROM docs GROUP BY stage,status")?;
    for row in stmt.query_map([], |r| {
        Ok((
            r.get::<_, String>(0)?,
            r.get::<_, String>(1)?,
            r.get::<_, i64>(2)?,
        ))
    })? {
        let (stage, status, n) = row?;
        counts.insert(format!("{stage}_{status}"), json!(n));
    }
    let mut stmt =
        db.prepare("SELECT path,stage,error FROM docs WHERE status='failed' ORDER BY id")?;
    let errors=stmt.query_map([],|r|{
        let path:Vec<u8>=r.get(0)?;
        Ok(json!({"path":crate::markdown::adjacent::path_value(Path::new(OsStr::from_bytes(&path))),"stage":r.get::<_,String>(1)?,"reason":r.get::<_,String>(2)?}))
    })?.collect::<rusqlite::Result<Vec<_>>>()?;
    let (total,markdown,active,waiting,classified,eligible,published):(i64,i64,i64,i64,i64,i64,i64)=db.query_row("SELECT count(*),count(md_hash),count(*) FILTER(WHERE status IN ('ready','running')),count(*) FILTER(WHERE status='waiting'),count(system),count(*) FILTER(WHERE system='5e'),count(*) FILTER(WHERE stage='format' AND status='done') FROM docs",[],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?,r.get(5)?,r.get(6)?)))?;
    let undetermined: i64 = db.query_row(
        "SELECT count(*) FROM docs WHERE system='undetermined'",
        [],
        |r| r.get(0),
    )?;
    let mut dependencies = serde_json::Map::new();
    let mut stmt=db.prepare("SELECT s.name,s.after,count(d.id),s.reason FROM services s LEFT JOIN docs d ON d.stage='model' AND d.status IN ('ready','waiting') AND d.provider=s.name GROUP BY s.name")?;
    for row in stmt.query_map([], |r| {
        Ok((
            r.get::<_, String>(0)?,
            r.get::<_, i64>(1)?,
            r.get::<_, i64>(2)?,
            r.get::<_, String>(3)?,
        ))
    })? {
        let (name, next, count, reason) = row?;
        dependencies.insert(
            name,
            json!({"last_error":reason,"documents":count,"next_probe_unix":next}),
        );
    }
    let share_wait: bool = db.query_row(
        "SELECT EXISTS(SELECT 1 FROM progress WHERE name='share' AND value='waiting')",
        [],
        |r| r.get(0),
    )?;
    let frozen: bool = db.query_row("SELECT frozen FROM batch", [], |r| r.get(0))?;
    let phase = if !frozen {
        "inventory"
    } else if share_wait && active + waiting > 0 {
        "waiting_for_share"
    } else if active > 0 {
        "running"
    } else if waiting > 0 {
        "waiting"
    } else if !errors.is_empty() {
        "finished_with_exceptions"
    } else {
        "complete"
    };
    Ok(
        json!({"phase":phase,"total":total,"markdown_published":markdown,"classified":classified,"classification_pending":markdown-classified,"undetermined":undetermined,"services":dependencies,"eligible_5e":eligible,"5etools_published":published,"counts":counts,"exceptions":errors}),
    )
}

impl Batch {
    pub(super) fn directory(&self, rel: &Path) -> Result<ControlDirectory> {
        ControlDirectory::open(&self.root, &self.identity, rel.parent().unwrap())
    }
    fn advance_markdown(&self, id: i64, hash: &str) -> Result<()> {
        self.db.execute(
            "UPDATE docs SET md_hash=?,stage='classify',status='ready',error=NULL WHERE id=?",
            params![hash, id],
        )?;
        Ok(())
    }
    fn check_record(&self, dir: &ControlDirectory) -> Result<Value> {
        let file = Path::new("current-documents.json");
        if let Some(bytes) = dir.read(file)? {
            let record: Value = serde_json::from_slice(&bytes)?;
            if record["generator"] != "rpg-source-select"
                || !matches!(record["schema_version"].as_u64(), Some(1 | 2))
                || !record["documents"].is_array()
            {
                return Err(invalid("foreign directory record"));
            }
            return Ok(record);
        }
        Ok(
            json!({"generator":"rpg-source-select","schema_version":2,"selection_id":"current-library-batch","documents":[]}),
        )
    }
    fn markdown_record(
        &self,
        id: i64,
        dir: &ControlDirectory,
        plan: &FilePlan,
    ) -> Result<Option<Value>> {
        let mut record = self.check_record(dir)?;
        let (path, sha): (Vec<u8>, String) =
            self.db
                .query_row("SELECT path,source_hash FROM docs WHERE id=?", [id], |r| {
                    Ok((r.get(0)?, r.get(1)?))
                })?;
        let pdf = Path::new(OsStr::from_bytes(&path)).file_name().unwrap();
        let name = crate::markdown::adjacent::path_value(Path::new(pdf));
        let entry = json!({"generator":"rpg-library-batch","pdf":name,"pdf_sha256":sha,"markdown":crate::markdown::adjacent::path_value(&plan.target),"markdown_sha256":plan.after,"status":"published"});
        let docs = record["documents"].as_array_mut().unwrap();
        if let Some(existing) = docs.iter_mut().find(|d| d["pdf"] == name) {
            if existing["markdown"] != entry["markdown"]
                || existing["pdf_sha256"] != entry["pdf_sha256"]
                || !matches!(
                    existing["generator"].as_str(),
                    Some("rpg-library-batch" | "rpg-source-select")
                )
            {
                return Err(invalid("conflicting directory entry for PDF"));
            }
            if existing["status"] == "published"
                && existing["markdown_sha256"] == entry["markdown_sha256"]
            {
                return Ok(None);
            }
            if !matches!(
                existing["status"].as_str(),
                Some("pending" | "running" | "failed" | "needs_ocr_or_visual_review")
            ) {
                return Err(invalid("conflicting publication record"));
            }
            existing["status"] = entry["status"].clone();
            existing["markdown_sha256"] = entry["markdown_sha256"].clone();
        } else {
            docs.push(entry)
        }
        Ok(Some(record))
    }
    fn finish_intent(&self, id: i64, dir: &ControlDirectory, plan: &FilePlan) -> Result<()> {
        let _lock = dir.lock()?;
        let record = self.markdown_record(id, dir, plan)?;
        if dir.hash(&plan.target)?.as_ref() != Some(&plan.after) {
            dir.install(plan)?;
        }
        if let Some(record) = record {
            dir.write_control(
                Path::new("current-documents.json"),
                &serde_json::to_vec_pretty(&record)?,
            )?;
        }
        dir.cleanup(plan)?;
        let tx = self.db.unchecked_transaction()?;
        self.advance_markdown(id, &plan.after)?;
        self.db.execute("DELETE FROM intents WHERE doc=?", [id])?;
        tx.commit()?;
        Ok(())
    }
    pub(super) fn recover(&self, id: i64, rel: &Path) -> Result<bool> {
        let plan: Option<String> = self
            .db
            .query_row("SELECT plan FROM intents WHERE doc=?", [id], |r| r.get(0))
            .optional()?;
        if let Some(plan) = plan {
            self.finish_intent(id, &self.directory(rel)?, &serde_json::from_str(&plan)?)?;
            return Ok(true);
        }
        Ok(false)
    }
    pub(super) fn publish(&self, id: i64, rel: &Path, md: Markdown) -> Result<()> {
        match md {
            Markdown::Existing { hash, system, kind } => match system {
                Some(system) => {
                    let (stage, status) = if system == "5e" {
                        ("plan", "ready")
                    } else {
                        ("classify", "done")
                    };
                    self.db.execute("UPDATE docs SET md_hash=?,system=?,kind=?,stage=?,status=?,error=NULL WHERE id=?",params![hash,system,kind,stage,status,id])?;
                    Ok(())
                }
                None => self.advance_markdown(id, &hash),
            },
            Markdown::Extracted { bytes, source_hash } => {
                let dir = self.directory(rel)?;
                let target = Path::new(rel.file_name().unwrap()).with_extension("md");
                self.check_record(&dir)?;
                let plan = dir.stage(&target, &bytes, None)?;
                let tx = self.db.unchecked_transaction()?;
                self.db.execute(
                    "UPDATE docs SET source_hash=? WHERE id=?",
                    params![source_hash, id],
                )?;
                self.db.execute(
                    "INSERT INTO intents VALUES(?,?,?)",
                    params![
                        id,
                        target.as_os_str().as_bytes(),
                        serde_json::to_string(&plan)?
                    ],
                )?;
                tx.commit()?;
                self.finish_intent(id, &dir, &plan)
            }
        }
    }
    fn record_error(&self, id: i64, err: SelectionError) -> Result<()> {
        if crate::inventory::root_identity(&self.root).ok().as_ref() != Some(&self.identity) {
            self.db.execute(
                "UPDATE docs SET status='ready',error='share unavailable' WHERE id=?",
                [id],
            )?;
        } else {
            let transient = match &err {
                SelectionError::Io(e) => matches!(
                    e.raw_os_error(),
                    Some(
                        libc::ESTALE
                            | libc::EIO
                            | libc::ETIMEDOUT
                            | libc::ENOSPC
                            | libc::EAGAIN
                            | libc::ENETDOWN
                            | libc::ENETUNREACH
                    )
                ),
                SelectionError::Invalid(reason) => {
                    reason.contains("timed out") || reason.contains("timeout")
                }
                _ => false,
            };
            if transient && self.db.execute("UPDATE docs SET status='ready',attempts=attempts+1,error=? WHERE id=? AND attempts<2",params![err.to_string(),id])?==1{
                eprintln!("retrying document {id}: {err}");return Ok(())
            }
            eprintln!("document {id}: {err}");
            self.db.execute(
                "UPDATE docs SET status='failed',error=? WHERE id=?",
                params![err.to_string(), id],
            )?;
        }
        Ok(())
    }
    fn claimable(
        &self,
        clef_available: bool,
        inkling_available: bool,
    ) -> Result<Option<(i64, PathBuf, String)>> {
        // Each lookup is an indexed seek. Backed-off providers never require
        // scanning other waiting documents to find an eligible Markdown job.
        for (stage, provider) in [
            ("publish", None),
            ("assemble", None),
            ("plan", None),
            ("classify", None),
            ("model", Some("clef")),
            ("model", Some("inkling")),
            ("markdown", None),
        ] {
            if (provider == Some("clef") && !clef_available)
                || (provider == Some("inkling") && !inkling_available)
            {
                continue;
            }
            let row: Option<(i64, Vec<u8>)> = if let Some(provider) = provider {
                self.db.query_row("SELECT id,path FROM docs WHERE status='ready' AND stage=? AND provider=? ORDER BY id LIMIT 1",params![stage,provider],|r|Ok((r.get(0)?,r.get(1)?))).optional()?
            } else {
                self.db.query_row("SELECT id,path FROM docs WHERE status='ready' AND stage=? ORDER BY id LIMIT 1",[stage],|r|Ok((r.get(0)?,r.get(1)?))).optional()?
            };
            if let Some((id, path)) = row {
                return Ok(Some((
                    id,
                    PathBuf::from(OsStr::from_bytes(&path)),
                    stage.into(),
                )));
            }
        }
        Ok(None)
    }
    pub fn run(&mut self, workers: usize) -> Result<Value> {
        if workers == 0 {
            return Err(invalid("workers must be positive"));
        }
        enum Work {
            Md(Result<Markdown>),
            Generation(Result<super::formatting::Generation>),
            Model {
                i: i64,
                provider: String,
                reply: Value,
            },
        }
        let pool = super::models::Pool::default();
        let (tx, rx) = mpsc::channel();
        thread::scope(|scope| -> Result<()> {
            let mut active = 0;
            let mut providers = [0usize; 2];
            let mut next_log = self.terminal_count()? / 100 * 100 + 100;
            let mut share_wait = self.db.query_row(
                "SELECT EXISTS(SELECT 1 FROM progress WHERE name='share' AND value='waiting')",
                [],
                |r| r.get::<_, bool>(0),
            )?;
            loop {
                let online = self.share_online()?;
                if online == share_wait {
                    self.db.execute(
                        "INSERT OR REPLACE INTO progress VALUES('share',?)",
                        [if online { "online" } else { "waiting" }],
                    )?;
                    eprintln!(
                        "{}",
                        if online {
                            "library share recovered"
                        } else {
                            "waiting for library share"
                        }
                    );
                }
                share_wait = !online;
                if online && active < workers {
                    let mut permit = [false; 2];
                    for (slot, name, limit) in [(0, "clef", 1), (1, "inkling", 8)] {
                        permit[slot] = match self.backoff(name)? {
                            None => providers[slot] < limit,
                            Some(delay) if delay <= 0 && providers[slot] == 0 => {
                                self.wake_probe(name)?;
                                true
                            }
                            _ => false,
                        };
                    }
                    if let Some((id, rel, stage)) = self.claimable(permit[0], permit[1])? {
                        self.db
                            .execute("UPDATE docs SET status='running' WHERE id=?", [id])?;
                        let step = (|| -> Result<()> {
                            match stage.as_str() {
                                "markdown" => {
                                    if self.recover(id, &rel)? {
                                        return Ok(());
                                    }
                                    let (root, identity, tx) =
                                        (self.root.clone(), self.identity.clone(), tx.clone());
                                    scope.spawn(move || {
                                        let result = std::panic::catch_unwind(|| {
                                            markdown::extract(&root, &identity, &rel)
                                        })
                                        .unwrap_or_else(|_| {
                                            Err(invalid("Markdown worker panicked"))
                                        });
                                        let _ = tx.send((id, rel, Work::Md(result)));
                                    });
                                    active += 1;
                                }
                                "classify" => self.classify(id, &rel)?,
                                "model" => {
                                    let (i, provider, request) = self.next_request(id)?;
                                    let slot = usize::from(provider == "inkling");
                                    let (pool, tx) = (&pool, tx.clone());
                                    scope.spawn(move || {
                                        let reply = std::panic::catch_unwind(|| {
                                            pool.call(&request)
                                        })
                                        .unwrap_or_else(
                                            |_| json!({"unavailable":"bridge worker panicked"}),
                                        );
                                        let _ =
                                            tx.send((id, rel, Work::Model { i, provider, reply }));
                                    });
                                    providers[slot] += 1;
                                    active += 1;
                                }
                                "plan" => self.plan_format(id, &rel)?,
                                "assemble" => {
                                    let input = self.assembly_input(id, &rel)?;
                                    let tx = tx.clone();
                                    scope.spawn(move || {
                                        let out = std::panic::catch_unwind(|| input.generate(&rel))
                                            .unwrap_or_else(|_| {
                                                Err(invalid("assembly worker panicked"))
                                            });
                                        let _ = tx.send((id, rel, Work::Generation(out)));
                                    });
                                    active += 1;
                                }
                                "publish" => self.publish_generation(id, &rel)?,
                                _ => return Err(invalid(format!("unknown stage {stage}"))),
                            };
                            Ok(())
                        })();
                        if let Err(e) = step {
                            self.record_error(id, e)?
                        }
                        self.log_terminal(&mut next_log)?;
                        continue;
                    }
                }
                if active == 0 {
                    let pending:bool=self.db.query_row("SELECT EXISTS(SELECT 1 FROM docs WHERE status IN ('ready','running','waiting'))",[],|r|r.get(0))?;
                    if !pending {
                        break;
                    }
                    thread::sleep(Duration::from_secs(1));
                    continue;
                }
                let (id, rel, result) = rx.recv().map_err(|_| invalid("worker channel closed"))?;
                active -= 1;
                let updated = match result {
                    Work::Generation(result) => {
                        result.and_then(|out| self.save_generation(id, out))
                    }
                    Work::Md(result) => result.and_then(|md| self.publish(id, &rel, md)),
                    Work::Model { i, provider, reply } => {
                        providers[usize::from(provider == "inkling")] -= 1;
                        self.accept(id, i, &provider, reply)
                    }
                };
                if let Err(e) = updated {
                    self.record_error(id, e)?
                }
                self.log_terminal(&mut next_log)?;
            }
            Ok(())
        })?;
        status(&self.db)
    }
    fn terminal_count(&self) -> Result<i64> {
        Ok(self
            .db
            .query_row("SELECT terminal FROM stats", [], |r| r.get(0))?)
    }
    fn log_terminal(&self, next: &mut i64) -> Result<()> {
        if self.terminal_count()? >= *next {
            eprintln!("{}", status(&self.db)?);
            *next += 100
        }
        Ok(())
    }
}
