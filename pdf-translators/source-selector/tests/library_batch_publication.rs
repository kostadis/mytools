use rpg_source_select::library_batch::Batch;
use rusqlite::{Connection, params};
use std::{fs, process::Command};
#[test]
fn recover_between_verified_json_and_report_without_model_calls() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("library");
    fs::create_dir(&root).unwrap();
    fs::write(root.join("book.pdf"), b"fixture").unwrap();
    let state = tmp.path().join("state");
    drop(Batch::start(&root, &state).unwrap());
    let sql = Connection::open(&state).unwrap();
    let doc = br#"{"fixture":"verified generation"}"#;
    sql.execute(
        "INSERT INTO generations VALUES(1,?,?)",
        params![doc.as_slice(), b"report".as_slice()],
    )
    .unwrap();
    sql.execute(
        "UPDATE docs SET stage='publish',md_hash='test',system='5e'",
        [],
    )
    .unwrap();
    sql.execute_batch("CREATE TRIGGER interruption BEFORE INSERT ON intents WHEN CAST(NEW.target AS TEXT) LIKE '%-report.json' BEGIN SELECT RAISE(FAIL,'interruption'); END;").unwrap();
    let run = |arg: &str| {
        Command::new(env!("CARGO_BIN_EXE_rpg-source-select"))
            .args(["library-batch", arg, "--state"])
            .arg(&state)
            .output()
            .unwrap()
    };
    assert!(!run("resume").status.success());
    assert_eq!(fs::read(root.join("book.5etools.json")).unwrap(), doc);
    assert!(!root.join("book.5etools-report.json").exists());
    sql.execute_batch("DROP TRIGGER interruption").unwrap();
    let before = fs::metadata(root.join("book.5etools.json"))
        .unwrap()
        .modified()
        .unwrap();
    assert!(run("retry-failed").status.success());
    assert_eq!(
        fs::read(root.join("book.5etools-report.json")).unwrap(),
        b"report"
    );
    assert_eq!(
        before,
        fs::metadata(root.join("book.5etools.json"))
            .unwrap()
            .modified()
            .unwrap()
    );
    let calls: i64 = sql
        .query_row("SELECT count(*) FROM questions", [], |r| r.get(0))
        .unwrap();
    assert_eq!(calls, 0);
}
