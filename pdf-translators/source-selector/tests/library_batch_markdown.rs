mod common;
use std::{fs, process::Command};
#[test]
fn broken_pdf_is_a_targetable_exception() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("books");
    fs::create_dir(&root).unwrap();
    fs::write(root.join("broken.pdf"), b"not pdf").unwrap();
    let db = tmp.path().join("batch.db");
    let run = |cmd: &str| {
        let mut c = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"));
        c.args(["library-batch", cmd, "--state"]).arg(&db);
        if cmd == "start" {
            c.arg("--root").arg(&root);
        }
        c.output().unwrap()
    };
    assert!(!run("start").status.success());
    let status: serde_json::Value = serde_json::from_slice(&run("status").stdout).unwrap();
    assert_eq!(status["exceptions"][0]["path"], "broken.pdf");
    assert_eq!(status["phase"], "finished_with_exceptions");
    assert!(!root.join("broken.md").exists());
}

#[test]
fn attested_manifest_supplies_known_other_system_without_model_work() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("books");
    fs::create_dir(&root).unwrap();
    let pdf = root.join("a.pdf");
    common::pdf(&pdf, "Other system", "", false);
    let md = b"attested material";
    fs::write(root.join("a.md"), md).unwrap();
    let record = serde_json::json!({"generator":"rpg-source-select","schema_version":2,"selection_id":"current","documents":[{"pdf":"a.pdf","markdown":"a.md","status":"published","system":"Pathfinder","pdf_sha256":rpg_source_select::grouping::hash_source(&pdf).unwrap(),"markdown_sha256":rpg_source_select::digest(md)}]});
    fs::write(root.join("current-documents.json"), record.to_string()).unwrap();
    let db = tmp.path().join("batch");
    let mut run = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"))
        .args(["library-batch", "start", "--state"])
        .arg(&db)
        .arg("--root")
        .arg(&root)
        .env("RPG_CLEF_URL", "http://127.0.0.1:1")
        .spawn()
        .unwrap();
    let start = std::time::Instant::now();
    loop {
        if let Some(status) = run.try_wait().unwrap() {
            assert!(status.success());
            break;
        }
        if start.elapsed().as_secs() > 2 {
            run.kill().unwrap();
            run.wait().unwrap();
            panic!("attested system waited on provider")
        }
        std::thread::sleep(std::time::Duration::from_millis(20))
    }
    let sql = rusqlite::Connection::open(db).unwrap();
    let system: String = sql
        .query_row("SELECT system FROM docs", [], |r| r.get(0))
        .unwrap();
    assert_eq!(system, "other");
}
