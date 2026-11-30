//! Source-copy assembly. Model decisions select representation only.
use regex::Regex;
use serde_json::{Value, json};
use std::{collections::BTreeMap, sync::LazyLock};

static PAGE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?s)\n## PDF page ([0-9]+)\n\n(?:No native text extracted for this page\.\n\n)?<pre>\n([^<]*)</pre>\n").unwrap()
});
static BREAK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\n[\t ]*\n(?:[\t ]*\n)*").unwrap());
pub fn inventory(md: &str) -> Vec<String> {
    let Some((header, body)) = md.split_once("\n---\n") else {
        return vec![md.into()];
    };
    if !header.starts_with("---\n")
        || !header.lines().any(|l| {
            matches!(
                l,
                "generator: \"rpg-library-batch\"" | "generator: \"rpg-source-select\""
            )
        })
    {
        return vec![md.into()];
    }
    let mut pages = Vec::new();
    let mut at = 0;
    for cap in PAGE.captures_iter(body) {
        let m = cap.get(0).unwrap();
        let gap = &body[at..m.start()];
        if (pages.is_empty()
            && !gap.lines().all(|l| {
                l.trim().is_empty()
                    || l.starts_with("[Source PDF](")
                    || l.starts_with("# ")
                    || l == "Native PDF text. Images and reading order may need visual review."
            }))
            || (!pages.is_empty() && !gap.trim().is_empty())
            || cap[1].parse::<usize>().ok() != Some(pages.len() + 1)
        {
            return vec![md.into()];
        }
        pages.push(
            cap[2]
                .replace("&lt;", "<")
                .replace("&gt;", ">")
                .replace("&amp;", "&"),
        );
        at = m.end();
    }
    if pages.is_empty() || !body[at..].trim().is_empty() {
        vec![md.into()]
    } else {
        pages
    }
}
pub struct Passage<'a> {
    pub id: String,
    pub page: usize,
    pub start: usize,
    pub text: &'a str,
}
pub fn passages(pages: &[String]) -> Vec<Passage<'_>> {
    let mut result = Vec::new();
    for (page, text) in pages.iter().enumerate() {
        let mut start = 0;
        for end in BREAK
            .find_iter(text)
            .map(|m| m.end())
            .chain(std::iter::once(text.len()))
        {
            if end > start {
                result.push(Passage {
                    id: format!("p{page}b{start}"),
                    page,
                    start,
                    text: &text[start..end],
                });
            }
            start = end;
        }
    }
    result
}
// The renderer interprets HTML and inline 5etools tags in string leaves.
// Entity-encode their introducers so decoding the visible text is reversible.
fn renderer_literal(text: &str) -> String {
    text.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace("{@", "&#123;@")
        .replace("{#", "&#123;#")
}
pub type Labels = BTreeMap<String, String>;
pub fn assemble(
    pages: &[String],
    labels: &Labels,
    id: &str,
    title: &str,
    kind: &str,
) -> (Value, Value) {
    let key = format!("{kind}Data");
    let mut sections: Vec<_> = (1..=pages.len())
        .map(|p| json!({"type":"section","name":format!("PDF page {p}"),"entries":[]}))
        .collect();
    let mut ranges = vec![];
    for p in passages(pages) {
        let entries = sections[p.page]["entries"].as_array_mut().unwrap();
        let role = labels.get(&p.id).map(String::as_str).unwrap_or("uncertain");
        let path = format!("/{key}/0/data/{}/entries/{}", p.page, entries.len());
        let literal = renderer_literal(p.text);
        let (node, suffix) = match role {
            "heading" => (
                json!({"type":"entries","name":literal,"entries":[]}),
                "/name".to_owned(),
            ),
            "quote" => (
                json!({"type":"quote","skipMarks":true,"entries":[literal]}),
                "/entries/0".into(),
            ),
            "readaloud" | "list_item" => {
                let (typ, field) = if role == "readaloud" {
                    ("insetReadaloud", "entries")
                } else {
                    ("list", "items")
                };
                if entries.last().is_some_and(|e| e["type"] == typ) {
                    let index = entries.len() - 1;
                    let items = entries[index][field].as_array_mut().unwrap();
                    let offset = items.len();
                    items.push(json!(literal));
                    ranges.push(json!({"id":p.id,"page":p.page,"start":p.start,"end":p.start+p.text.len(),"role":role,"pointer":format!("/{key}/0/data/{}/entries/{index}/{field}/{offset}",p.page)}));
                    continue;
                }
                (json!({"type":typ,(field):[literal]}), format!("/{field}/0"))
            }
            _ => (json!(literal), String::new()),
        };
        entries.push(node);
        ranges.push(json!({"id":p.id,"page":p.page,"start":p.start,"end":p.start+p.text.len(),"role":role,"pointer":format!("{path}{suffix}")}));
    }
    let toc: Vec<_> = sections
        .iter()
        .map(|s| json!({"name":s["name"],"headers":[]}))
        .collect();
    (
        json!({"_meta":{"sources":[{"json":id,"abbreviation":id,"full":title}]},(kind):[{"id":id,"source":id,"name":title,"contents":toc}],(key):[{"id":id,"source":id,"data":sections}]}),
        json!(ranges),
    )
}
pub fn verify(doc: &Value, map: &Value, pages: &[String], kind: &str) -> Result<(), String> {
    let ranges = map.as_array().ok_or("invalid source map")?;
    let spans = passages(pages);
    if ranges.len() != spans.len() {
        return Err("source map length mismatch".into());
    }
    let mut labels = Labels::new();
    for (span, r) in spans.iter().zip(ranges) {
        if r["id"] != span.id
            || r["start"] != span.start
            || r["end"] != span.start + span.text.len()
            || r["page"] != span.page
            || doc
                .pointer(r["pointer"].as_str().ok_or("missing pointer")?)
                .and_then(Value::as_str)
                != Some(renderer_literal(span.text).as_str())
        {
            return Err(format!("source mismatch: {}", span.id));
        }
        labels.insert(
            span.id.clone(),
            r["role"].as_str().ok_or("missing role")?.into(),
        );
    }
    let head = &doc[kind][0];
    let (expected, expected_map) = assemble(
        pages,
        &labels,
        head["id"].as_str().ok_or("missing id")?,
        head["name"].as_str().ok_or("missing title")?,
        kind,
    );
    if doc != &expected || map != &expected_map {
        return Err("unowned or misplaced output".into());
    }
    Ok(())
}
