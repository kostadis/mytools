use super::{models::question, *};
use crate::markdown::adjacent::{ControlDirectory, FilePlan};
use rpg_markdown_5etools::{assemble, inventory, passages, verify};
use rusqlite::OptionalExtension;
use serde_json::json;
use std::{
    io::Write,
    process::{Command, Stdio},
};
impl Batch {
    pub(super) fn reuse_generation(&self, id: i64, rel: &Path, md: &str) -> Result<bool> {
        let dir = self.directory(rel)?;
        let pdf = Path::new(rel.file_name().unwrap());
        let Some(report) = dir.read(&pdf.with_extension("5etools-report.json"))? else {
            return Ok(false);
        };
        let Ok(report) = serde_json::from_slice::<serde_json::Value>(&report) else {
            return Ok(false);
        };
        let source = format!("RPG{}", &digest(rel.as_os_str().as_bytes())[..20]);
        if report["source_id"] != source
            || report["markdown_sha256"] != digest(md.as_bytes())
            || !matches!(
                report["renderer"].as_str(),
                Some("passed" | "renderer_not_run")
            )
        {
            return Ok(false);
        }
        let Some(bytes) = dir.read(&pdf.with_extension("5etools.json"))? else {
            return Ok(false);
        };
        if report["generation"] != digest(&bytes) {
            return Ok(false);
        }
        let doc: serde_json::Value = serde_json::from_slice(&bytes)?;
        let kind = if doc.get("adventure").is_some() {
            "adventure"
        } else {
            "book"
        };
        if doc[kind][0]["id"] != source
            || verify(&doc, &report["ranges"], &inventory(md), kind).is_err()
        {
            return Ok(false);
        }
        self.db.execute(
            "UPDATE docs SET kind=?,system='5e',stage='format',status='done',error=NULL WHERE id=?",
            params![kind, id],
        )?;
        Ok(true)
    }
    pub(super) fn plan_format(&self, id: i64, rel: &Path) -> Result<()> {
        let md = self.read_md(id, rel)?;
        if self.reuse_generation(id, rel, &md)? {
            return Ok(());
        }
        let pages = inventory(&md);
        let criteria = json!({"paragraph":"Game master prose, including rulings and backstory","heading":"Standalone section title","quote":"Quotation or epigraph","readaloud":"Scene description explicitly intended for players","list_item":"One item of a list","uncertain":"Mixed or unclear passage"});
        let tx = self.db.unchecked_transaction()?;
        let mut count = 0;
        let mut state = String::new();
        let mut questions = serde_json::Map::new();
        for span in passages(&pages) {
            if span.text.len() > 28 * 1024 || span.text.trim().is_empty() {
                continue;
            }
            if !questions.is_empty()
                && (questions.len() == 12 || state.len() + span.text.len() + 80 > 32 * 1024)
            {
                self.add_questions(id, "format", &state, json!(questions))?;
                questions.clear();
                state.clear();
                count += 1;
            }
            state.push_str(&format!("\n{}\n{}", span.id, span.text));
            questions.insert(span.id.clone(),question(&format!("Choose the role of the entire source passage {}. Leave mixed text uncertain.",span.id),&criteria));
        }
        if !questions.is_empty() {
            self.add_questions(id, "format", &state, json!(questions))?;
            count += 1
        }
        self.advance(id, if count > 0 { "model" } else { "assemble" })?;
        tx.commit()?;
        Ok(())
    }
    pub(super) fn assembly_input(&self, id: i64, rel: &Path) -> Result<Assembly> {
        Ok(Assembly {
            md: self.read_md(id, rel)?,
            labels: self.labels(id, "format")?,
            kind: self
                .db
                .query_row("SELECT kind FROM docs WHERE id=?", [id], |r| r.get(0))?,
        })
    }
    pub(super) fn save_generation(&self, id: i64, output: Generation) -> Result<()> {
        let tx = self.db.unchecked_transaction()?;
        self.db.execute(
            "INSERT INTO generations(doc,json,report) VALUES(?,?,?)",
            params![id, output.bytes, output.report],
        )?;
        self.advance(id, "publish")?;
        tx.commit()?;
        Ok(())
    }
    fn install_part(
        &self,
        id: i64,
        dir: &ControlDirectory,
        target: &Path,
        bytes: &[u8],
    ) -> Result<()> {
        let target_bytes = target.as_os_str().as_bytes();
        let intent: Option<String> = self
            .db
            .query_row(
                "SELECT plan FROM intents WHERE doc=? AND target=?",
                params![id, target_bytes],
                |r| r.get(0),
            )
            .optional()?;
        let plan: FilePlan = if let Some(plan) = intent {
            serde_json::from_str(&plan)?
        } else {
            let plan = dir.stage(target, bytes, None)?;
            self.db.execute(
                "INSERT INTO intents VALUES(?,?,?)",
                params![id, target_bytes, serde_json::to_string(&plan)?],
            )?;
            plan
        };
        if dir.hash(target)?.as_ref() != Some(&plan.after) {
            dir.install(&plan)?;
        }
        dir.cleanup(&plan)?;
        Ok(())
    }
    pub(super) fn publish_generation(&self, id: i64, rel: &Path) -> Result<()> {
        let (bytes, report): (Vec<u8>, Vec<u8>) = self.db.query_row(
            "SELECT json,report FROM generations WHERE doc=?",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )?;
        let dir = self.directory(rel)?;
        let pdf = Path::new(rel.file_name().unwrap());
        let json = pdf.with_extension("5etools.json");
        let sidecar = pdf.with_extension("5etools-report.json");
        for target in [&json, &sidecar] {
            let intent: bool = self.db.query_row(
                "SELECT EXISTS(SELECT 1 FROM intents WHERE doc=? AND target=?)",
                params![id, target.as_os_str().as_bytes()],
                |r| r.get(0),
            )?;
            if !intent && dir.hash(target)?.is_some() {
                return Err(invalid(format!(
                    "existing destination: {}",
                    target.display()
                )));
            }
        }
        self.install_part(id, &dir, &json, &bytes)?;
        self.install_part(id, &dir, &sidecar, &report)?;
        let tx = self.db.unchecked_transaction()?;
        self.db.execute("DELETE FROM intents WHERE doc=?", [id])?;
        self.db
            .execute("DELETE FROM generations WHERE doc=?", [id])?;
        self.db.execute(
            "UPDATE docs SET stage='format',status='done',error=NULL WHERE id=?",
            [id],
        )?;
        tx.commit()?;
        Ok(())
    }
}

pub(super) struct Assembly {
    md: String,
    labels: rpg_markdown_5etools::Labels,
    kind: String,
}
pub(super) struct Generation {
    bytes: Vec<u8>,
    report: Vec<u8>,
}
impl Assembly {
    pub fn generate(self, rel: &Path) -> Result<Generation> {
        let Self { md, labels, kind } = self;
        let pages = inventory(&md);
        let source_id = format!("RPG{}", &digest(rel.as_os_str().as_bytes())[..20]);
        let title = rel.file_stem().unwrap().to_string_lossy();
        let (doc, map) = assemble(&pages, &labels, &source_id, &title, &kind);
        let bytes = serde_json::to_vec_pretty(&doc)?;
        verify(&serde_json::from_slice(&bytes)?, &map, &pages, &kind).map_err(invalid)?;
        let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("../lib/format_validate.py");
        let mut child = Command::new("python3")
            .arg("-B")
            .arg(script)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        child.stdin.take().unwrap().write_all(&bytes)?;
        let result = child.wait_with_output()?;
        if !result.status.success() {
            return Err(invalid(
                String::from_utf8_lossy(&result.stderr).into_owned(),
            ));
        }
        let renderer = String::from_utf8_lossy(&result.stdout);
        let fallback = map
            .as_array()
            .unwrap()
            .iter()
            .filter(|r| r["role"] == "uncertain")
            .count();
        let report = json!({"source_id":source_id,"markdown_sha256":digest(md.as_bytes()),"generation":digest(&bytes),"renderer":renderer.trim(),"fallback_passages":fallback,"ranges":map});
        Ok(Generation {
            bytes,
            report: serde_json::to_vec_pretty(&report)?,
        })
    }
}
