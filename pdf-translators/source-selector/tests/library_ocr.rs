mod common;

use rusqlite::Connection;
use serde_json::Value;
use std::{fs, os::unix::fs::PermissionsExt, path::Path, process::Command};

fn run(root: &Path, args: &[&str]) -> Value {
    let output = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"))
        .args(["library-batch", "ocr"])
        .args(args)
        .env(
            "PATH",
            format!("{}:{}", root.display(), std::env::var("PATH").unwrap()),
        )
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    serde_json::from_slice(&output.stdout).unwrap()
}

#[test]
fn prepare_resume_resolve_and_import() {
    let tmp = tempfile::tempdir().unwrap();
    let tmp = tmp.path();
    let root = tmp.join("books");
    fs::create_dir(&root).unwrap();
    let pdf = root.join("scan.pdf");
    common::pdf(&pdf, "fixture", "", false);
    common::pages(&pdf, 2);
    let state = tmp.join("batch.sqlite");
    drop(rpg_source_select::library_batch::Batch::start(&root, &state).unwrap());
    let db = Connection::open(&state).unwrap();
    db.execute(
        "UPDATE docs SET status='failed',error='PDF needs OCR: no native text'",
        [],
    )
    .unwrap();
    let recovery = tmp.join("recovery");
    let indra = tmp.join("indra-ocr");
    let calls = tmp.join("calls");
    fs::write(
        &indra,
        format!(
            r#"#!/bin/sh
if [ "$1" = --version ]; then echo "indra fixture"; exit; fi
echo invoked >> '{}'
case "$1" in
  */page-1.pdf) echo '{{"page":0,"markdown":"Recovered & searchable"}}';;
  *) echo '{{"page":0,"markdown":""}}';;
esac
"#,
            calls.display()
        ),
    )
    .unwrap();
    fs::set_permissions(&indra, fs::Permissions::from_mode(0o755)).unwrap();
    let paths = ["--recovery", recovery.to_str().unwrap()];
    let mut prepare = vec!["prepare", "--state", state.to_str().unwrap()];
    prepare.extend(paths);
    assert_eq!(run(tmp, &prepare)["pages"]["text"], 1);
    assert_eq!(run(tmp, &prepare)["pages"]["ambiguous"], 1);
    assert_eq!(fs::read_to_string(&calls).unwrap().lines().count(), 2);
    let mut import = vec!["import", "--state", state.to_str().unwrap()];
    import.extend(paths);
    assert_eq!(run(tmp, &import)["imported"], 0);
    let mut resolve = vec![
        "resolve",
        "--document",
        "scan.pdf",
        "--page",
        "2",
        "--as",
        "blank",
    ];
    resolve.extend(paths);
    run(tmp, &resolve);
    db.execute_batch(
        "CREATE TRIGGER interrupt_import BEFORE UPDATE OF md_hash ON docs
        BEGIN SELECT RAISE(ABORT,'fixture interruption after rename'); END;",
    )
    .unwrap();
    let interrupted = run(tmp, &import);
    assert_eq!(interrupted["imported"], 0);
    assert_eq!(interrupted["errors"].as_array().unwrap().len(), 1);
    let published = fs::read(root.join("scan.md")).unwrap();
    db.execute_batch("DROP TRIGGER interrupt_import").unwrap();
    assert_eq!(run(tmp, &import)["imported"], 1);
    assert_eq!(fs::read(root.join("scan.md")).unwrap(), published);
    assert_eq!(run(tmp, &import)["imported"], 0);
    let md = fs::read_to_string(root.join("scan.md")).unwrap();
    assert!(md.contains("Recovered &amp; searchable") && md.contains("## PDF page 2"));
    let stage: String = db
        .query_row("SELECT stage FROM docs", [], |r| r.get(0))
        .unwrap();
    assert_eq!(stage, "classify");
}

#[test]
fn paid_intent_survives_lost_response_and_is_never_automatically_resubmitted() {
    let tmp = tempfile::tempdir().unwrap();
    let tmp = tmp.path();
    let root = tmp.join("books");
    fs::create_dir(&root).unwrap();
    common::pdf(&root.join("scan.pdf"), "fixture", "", false);
    let state = tmp.join("batch.sqlite");
    drop(rpg_source_select::library_batch::Batch::start(&root, &state).unwrap());
    Connection::open(&state)
        .unwrap()
        .execute(
            "UPDATE docs SET status='failed', error='PDF needs OCR: no native text'",
            [],
        )
        .unwrap();
    let recovery = tmp.join("recovery");
    let shim = tmp.join("indra-ocr");
    fs::write(&shim, "#!/bin/sh\nif [ \"$1\" = --version ]; then echo indra; else echo '{\"page\":0,\"markdown\":\"\"}'; fi\n").unwrap();
    fs::set_permissions(shim, fs::Permissions::from_mode(0o755)).unwrap();
    let python = tmp.join("python3");
    let receipt = tmp.join("paid-calls");
    fs::write(
        &python,
        format!(
            "#!/bin/sh\nif [ \"$3\" = --check ]; then exit 0; fi\necho sent >> '{}'\nexit 1\n",
            receipt.display()
        ),
    )
    .unwrap();
    fs::set_permissions(python, fs::Permissions::from_mode(0o755)).unwrap();
    let recovery = recovery.to_str().unwrap();
    run(
        tmp,
        &[
            "prepare",
            "--state",
            state.to_str().unwrap(),
            "--recovery",
            recovery,
        ],
    );
    let fallback = ["fallback", "--max-paid-pages", "1", "--recovery", recovery];
    assert_eq!(run(tmp, &fallback)["paid_attempts"], 0);
    assert!(!receipt.exists());
    run(
        tmp,
        &[
            "resolve",
            "--document",
            "scan.pdf",
            "--page",
            "1",
            "--as",
            "missed-text",
            "--recovery",
            recovery,
        ],
    );
    assert_eq!(run(tmp, &fallback)["pages"]["paid_unknown"], 1);
    assert_eq!(run(tmp, &fallback)["paid_attempts"], 0);
    let db = Connection::open(Path::new(recovery).join("ocr.sqlite")).unwrap();
    db.execute(
        "INSERT INTO paid_responses VALUES(1,1,?)",
        [br#"{"pages":[{"index":0,"header":"Saved","markdown":"Paid result","footer":"Footer"}]}"#.as_slice()],
    ).unwrap();
    let resumed = run(tmp, &fallback);
    assert_eq!(resumed["paid_attempts"], 0);
    assert_eq!(resumed["complete"], 1);
    assert!(
        fs::read_to_string(Path::new(recovery).join("markdown/1.md"))
            .unwrap()
            .contains("Saved\n\nPaid result\n\nFooter")
    );
    assert_eq!(fs::read_to_string(receipt).unwrap().lines().count(), 1);
}
