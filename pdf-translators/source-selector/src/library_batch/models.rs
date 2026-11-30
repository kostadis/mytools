use super::*;
use rusqlite::OptionalExtension;
use serde_json::{Value, json};
use std::{
    io::{BufRead, BufReader, Read, Write},
    process::{Child, ChildStdin, ChildStdout, Command, Stdio},
    sync::Mutex,
};

struct Process {
    child: Child,
    input: ChildStdin,
    output: BufReader<ChildStdout>,
}
impl Drop for Process {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
impl Process {
    fn start() -> Result<Self> {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../lib/format_bridge.py");
        let mut child = Command::new("python3")
            .arg("-B")
            .arg(path)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        Ok(Self {
            input: child.stdin.take().unwrap(),
            output: BufReader::new(child.stdout.take().unwrap()),
            child,
        })
    }
    fn send(&mut self, request: &Value) -> Result<Value> {
        serde_json::to_writer(&mut self.input, request)?;
        self.input.write_all(b"\n")?;
        self.input.flush()?;
        let mut line = Vec::new();
        self.output
            .by_ref()
            .take(8 * 1024 * 1024 + 1)
            .read_until(b'\n', &mut line)?;
        if !line.ends_with(b"\n") || line.len() > 8 * 1024 * 1024 {
            return Err(invalid("bridge ended or exceeded response bound"));
        }
        Ok(serde_json::from_slice(&line)?)
    }
}
#[derive(Default)]
pub(super) struct Pool(Mutex<Vec<Process>>);
impl Pool {
    pub fn call(&self, request: &Value) -> Value {
        let process = self.0.lock().unwrap().pop();
        let result = (|| -> Result<Value> {
            let mut p = match process {
                Some(p) => p,
                None => Process::start()?,
            };
            let reply = p.send(request)?;
            self.0.lock().unwrap().push(p);
            Ok(reply)
        })();
        result.unwrap_or_else(|e| json!({"unavailable":e.to_string()}))
    }
}
pub(super) fn question(instructions: &str, criteria: &Value) -> Value {
    json!({"type":"choice","instructions":instructions,"criteria":criteria})
}
fn sample(md: &str) -> String {
    let pages = rpg_markdown_5etools::inventory(md);
    let mut excerpt = String::new();
    for index in [0, 1, pages.len() / 2, pages.len().saturating_sub(1)]
        .into_iter()
        .collect::<std::collections::BTreeSet<_>>()
    {
        if let Some(page) = pages.get(index) {
            excerpt.push_str(&format!("\nPDF page {}\n", index + 1));
            excerpt.extend(page.chars().take(1600))
        }
    }
    excerpt
}
impl Batch {
    pub(super) fn read_md(&self, id: i64, rel: &Path) -> Result<String> {
        let bytes = self
            .directory(rel)?
            .read(Path::new(rel.with_extension("md").file_name().unwrap()))?
            .ok_or_else(|| invalid("published Markdown missing"))?;
        let hash: String = self
            .db
            .query_row("SELECT md_hash FROM docs WHERE id=?", [id], |r| r.get(0))?;
        if digest(&bytes) != hash {
            return Err(invalid("published Markdown changed"));
        }
        String::from_utf8(bytes).map_err(|e| invalid(e.to_string()))
    }
    pub(super) fn add_questions(
        &self,
        id: i64,
        task: &str,
        state: &str,
        questions: Value,
    ) -> Result<()> {
        self.db.execute(
            "INSERT INTO questions(doc,task,provider,request) VALUES(?,?,'clef',?)",
            params![
                id,
                task,
                json!({"state":state,"questions":questions}).to_string()
            ],
        )?;
        Ok(())
    }
    pub(super) fn classify(&self, id: i64, rel: &Path) -> Result<()> {
        let md = self.read_md(id, rel)?;
        if self.reuse_generation(id, rel, &md)? {
            return Ok(());
        }
        let criteria = json!({"five":"The work explicitly supports D&D fifth edition or uses clearly identifying 5e rules.","other":"The work explicitly targets another edition or game system without 5e support.","uncertain":"System is unclear, generic, or a comparison merely mentions 5e."});
        let qs = json!({"system":question("Which system is this material intended for? Use evidence in the excerpts.",&criteria),"kind":question("Is this a playable adventure or a reference book?",&json!({"adventure":"Playable adventure or scenario","book":"Reference, supplement or uncertain"}))});
        let tx = self.db.unchecked_transaction()?;
        self.add_questions(id, "eligibility", &sample(&md), qs)?;
        self.advance(id, "model")?;
        tx.commit()?;
        Ok(())
    }
    pub(super) fn next_request(&self, id: i64) -> Result<(i64, String, Value)> {
        let (qid,provider,body):(i64,String,String)=self.db.query_row("SELECT id,provider,request FROM questions WHERE doc=? AND labels IS NULL ORDER BY id LIMIT 1",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?)))?;
        let mut request: Value = serde_json::from_str(&body)?;
        request["provider"] = json!(provider);
        Ok((qid, provider, request))
    }
    pub(super) fn accept(&self, id: i64, qid: i64, provider: &str, reply: Value) -> Result<()> {
        let tx = self.db.unchecked_transaction()?;
        if let Some(error) = reply["unavailable"].as_str() {
            self.db.execute("INSERT INTO services(name,after,delay,reason) VALUES(?,unixepoch()+5,5,?) ON CONFLICT(name) DO UPDATE SET delay=min(delay*2,300),after=unixepoch()+min(delay*2,300),reason=excluded.reason",params![provider,error])?;
            self.db.execute(
                "UPDATE docs SET status='waiting',error=? WHERE id=?",
                params![error, id],
            )?;
            eprintln!("{provider} unavailable: {error}");
            tx.commit()?;
            return Ok(());
        }
        let recovered = self
            .db
            .execute("DELETE FROM services WHERE name=?", [provider])?
            > 0;
        if recovered {
            eprintln!("{provider} recovered");
            self.db.execute("UPDATE docs SET status='ready',error=NULL WHERE status='waiting' AND stage='model' AND id IN (SELECT doc FROM questions WHERE labels IS NULL AND provider=?)",[provider])?;
        }
        if let Some(e) = reply["error"].as_str() {
            return Err(invalid(e));
        }
        let (task, body): (String, String) = self.db.query_row(
            "SELECT task,request FROM questions WHERE id=?",
            [qid],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )?;
        let request: Value = serde_json::from_str(&body)?;
        let mut unresolved = serde_json::Map::new();
        let mut accepted = serde_json::Map::new();
        for (key, question) in request["questions"]
            .as_object()
            .ok_or_else(|| invalid("missing questions"))?
        {
            let label = reply["labels"][key]
                .as_str()
                .filter(|v| question["criteria"].get(v).is_some())
                .unwrap_or("uncertain");
            if provider == "clef" && label == "uncertain" {
                unresolved.insert(key.clone(), question.clone());
            } else {
                accepted.insert(key.clone(), json!(label));
            }
        }
        // Retain exact evidence for auditing without storing a second full-text
        // corpus in the job queue. Only pending requests need plain JSON.
        fn compressed(json: &str) -> Result<Vec<u8>> {
            let mut encoder =
                flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::fast());
            encoder.write_all(json.as_bytes())?;
            Ok(encoder.finish()?)
        }
        self.db.execute(
            "UPDATE questions SET raw=?,labels=?,request=? WHERE id=?",
            params![
                compressed(&reply.to_string())?,
                json!(accepted).to_string(),
                compressed(&body)?,
                qid
            ],
        )?;
        if !unresolved.is_empty() {
            self.db.execute(
                "INSERT INTO questions(doc,task,provider,request) VALUES(?,?,'inkling',?)",
                params![
                    id,
                    task,
                    json!({"state":request["state"],"questions":unresolved}).to_string()
                ],
            )?;
        }
        let pending: bool = self.db.query_row(
            "SELECT EXISTS(SELECT 1 FROM questions WHERE doc=? AND labels IS NULL)",
            [id],
            |r| r.get(0),
        )?;
        if pending {
            self.advance(id, "model")?
        } else if task == "eligibility" {
            let labels = self.labels(id, "eligibility")?;
            let system = match labels.get("system").map(String::as_str) {
                Some("five") => "5e",
                Some("other") => "other",
                _ => "undetermined",
            };
            let kind = if labels.get("kind").is_some_and(|s| s == "adventure") {
                "adventure"
            } else {
                "book"
            };
            let (stage, status) = if system == "5e" {
                ("plan", "ready")
            } else {
                ("classify", "done")
            };
            self.db.execute(
                "UPDATE docs SET system=?,kind=?,stage=?,status=?,error=NULL WHERE id=?",
                params![system, kind, stage, status, id],
            )?;
        } else {
            self.advance(id, "assemble")?
        }
        tx.commit()?;
        Ok(())
    }
    pub(super) fn labels(&self, id: i64, task: &str) -> Result<rpg_markdown_5etools::Labels> {
        let mut result = rpg_markdown_5etools::Labels::new();
        let mut stmt=self.db.prepare("SELECT labels FROM questions WHERE doc=? AND task=? AND labels IS NOT NULL ORDER BY id")?;
        for row in stmt.query_map(params![id, task], |r| r.get::<_, String>(0))? {
            result.extend(serde_json::from_str::<rpg_markdown_5etools::Labels>(&row?)?)
        }
        Ok(result)
    }
    pub(super) fn advance(&self, id: i64, stage: &str) -> Result<()> {
        self.db.execute(
            "UPDATE docs SET stage=?1,status='ready',attempts=0,error=NULL,provider=(SELECT provider FROM questions WHERE doc=?2 AND labels IS NULL ORDER BY id LIMIT 1) WHERE id=?2",
            params![stage, id],
        )?;
        Ok(())
    }
    pub(super) fn wake_probe(&self, provider: &str) -> Result<()> {
        self.db.execute("UPDATE docs SET status='ready' WHERE id=(SELECT d.id FROM docs d WHERE d.status='waiting' AND (SELECT provider FROM questions WHERE doc=d.id AND labels IS NULL ORDER BY id LIMIT 1)=? ORDER BY d.id LIMIT 1)",[provider])?;
        Ok(())
    }
    pub(super) fn backoff(&self, provider: &str) -> Result<Option<i64>> {
        Ok(self
            .db
            .query_row(
                "SELECT after-unixepoch() FROM services WHERE name=?",
                [provider],
                |r| r.get(0),
            )
            .optional()?)
    }
}
