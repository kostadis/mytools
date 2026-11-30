use super::*;
use crate::{
    evidence::{PopplerExtractor, TextExtractor},
    markdown::{
        adjacent::{ControlDirectory, path_value},
        publication::escape,
        render::uri,
    },
};
use std::{process::Command, time::Duration};

pub(super) enum Markdown {
    Extracted {
        bytes: Vec<u8>,
        source_hash: String,
    },
    Existing {
        hash: String,
        system: Option<&'static str>,
        kind: &'static str,
    },
}

pub(super) fn extract(root: &Path, identity: &serde_json::Value, rel: &Path) -> Result<Markdown> {
    let source = crate::inventory::checked_path(root, rel)?;
    let dir = ControlDirectory::open(root, identity, rel.parent().unwrap())?;
    let pdf = Path::new(rel.file_name().unwrap());
    let target = pdf.with_extension("md");
    if let Some(hash) = dir.hash(&target)? {
        let source_hash = crate::grouping::hash_source(&source)?;
        if let Some(record) = dir.read(Path::new("current-documents.json"))? {
            let manifest: serde_json::Value = serde_json::from_slice(&record)?;
            if manifest["generator"] == "rpg-source-select"
                && let Some(entry) = manifest["documents"].as_array().and_then(|docs| {
                    docs.iter().find(|d| {
                        d["pdf"] == path_value(pdf)
                            && d["markdown"] == path_value(&target)
                            && d["pdf_sha256"] == source_hash
                            && d["status"] == "published"
                            && d["markdown_sha256"] == hash
                    })
                })
            {
                let system = match entry["system"]
                    .as_str()
                    .unwrap_or("")
                    .trim()
                    .to_ascii_lowercase()
                    .as_str()
                {
                    "5e" | "d&d 5e" | "dungeons & dragons 5th edition" => Some("5e"),
                    "other" | "pathfinder" | "pathfinder 2e" | "call of cthulhu" | "d&d 4e"
                    | "d&d 3.5" => Some("other"),
                    _ => None,
                };
                let kind = if entry["type"] == "adventure" {
                    "adventure"
                } else {
                    "book"
                };
                return Ok(Markdown::Existing { hash, system, kind });
            }
        }
        return Err(invalid(
            "existing Markdown has no matching publication receipt",
        ));
    }
    let info = Command::new("timeout")
        .args(["120", "pdfinfo"])
        .arg(&source)
        .env("LC_ALL", "C")
        .output()?;
    if info.status.code() == Some(124) {
        return Err(invalid("pdfinfo timed out"));
    }
    if !info.status.success() {
        return Err(invalid(format!(
            "pdfinfo failed: {}",
            String::from_utf8_lossy(&info.stderr)
        )));
    }
    let pages: u32 = String::from_utf8_lossy(&info.stdout)
        .lines()
        .find_map(|l| l.strip_prefix("Pages:")?.trim().parse().ok())
        .filter(|n| *n > 0)
        .ok_or_else(|| invalid("missing page count"))?;
    let mut md = format!(
        "---\ngenerator: \"rpg-library-batch\"\nsource_path: {}\npdf_pages: {pages}\n---\n\n[Source PDF]({})\n",
        path_value(rel),
        uri(pdf)
    );
    let extractor = PopplerExtractor::new("pdftotext".into(), Duration::from_secs(120));
    let mut readable = false;
    for first in (1..=pages).step_by(12) {
        let range: Vec<_> = (first..=pages.min(first.saturating_add(11))).collect();
        let parts = extractor.extract(&source, &range)?;
        if !parts.iter().map(|p| p.page).eq(range) {
            return Err(invalid("incomplete page coverage"));
        }
        for p in parts {
            readable |= !p.text.trim().is_empty();
            md.push_str(&format!(
                "\n## PDF page {}\n\n<pre>\n{}</pre>\n",
                p.page,
                escape(&p.text)
            ));
        }
    }
    if !readable {
        return Err(invalid("PDF needs OCR: no native text"));
    }
    Ok(Markdown::Extracted {
        bytes: md.into_bytes(),
        source_hash: crate::grouping::hash_source(&source)?,
    })
}
