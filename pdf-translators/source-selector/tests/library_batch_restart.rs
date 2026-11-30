mod common;
use rusqlite::Connection;
use serde_json::Value;
use std::{
    fs,
    os::unix::fs::PermissionsExt,
    path::Path,
    process::{Command, Stdio},
    time::{Duration, Instant},
};
fn wait_for(predicate: impl Fn() -> bool) {
    let start = Instant::now();
    while !predicate() {
        assert!(
            start.elapsed() < Duration::from_secs(30),
            "checkpoint deadline exceeded"
        );
        std::thread::sleep(Duration::from_millis(20))
    }
}
fn count(db: &Path, sql: &str) -> i64 {
    Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
        .and_then(|db| db.query_row(sql, [], |r| r.get(0)))
        .unwrap_or(0)
}
#[test]
fn kill_four_resume_one_recover_service_and_expand_again() {
    let temp = tempfile::tempdir().unwrap();
    let base = temp.path();
    let root = base.join("books");
    fs::create_dir(&root).unwrap();
    for i in 0..6 {
        common::pdf(
            &root.join(format!("book{i}.pdf")),
            "Rules for fifth edition",
            "",
            false,
        );
    }
    let pending = serde_json::json!({"generator":"rpg-source-select","selection_id":"prior","schema_version":2,"documents":[{"generator":"rpg-source-select","pdf":"book0.pdf","pdf_sha256":rpg_source_select::grouping::hash_source(&root.join("book0.pdf")).unwrap(),"markdown":"book0.md","status":"pending","work_id":"keep-this-id"}]});
    fs::write(root.join("current-documents.json"), pending.to_string()).unwrap();
    let db = base.join("state");
    let shim = base.join("python3");
    fs::write(
        &shim,
        r#"#!/bin/sh
case "$2" in
  */format_bridge.py) exec /usr/bin/python3 "$SHIM_DIR/fake.py";;
  *) exec /usr/bin/python3 "$@";;
esac
"#,
    )
    .unwrap();
    fs::set_permissions(&shim, fs::Permissions::from_mode(0o755)).unwrap();
    fs::write(base.join("fake.py"),r#"import sys, json, os
from pathlib import Path
base=Path(os.environ['SHIM_DIR'])
for line in sys.stdin:
    req=json.loads(line)
    if req['provider']=='inkling' and not (base/'online').exists():
        reply={'unavailable':'fixture service is offline'}
    else:
        reply={'labels':{k:('uncertain' if req['provider']=='clef' else 'five') if k=='system' else 'book' if k=='kind' else 'paragraph' for k in req['questions']}}
    print(json.dumps(reply),flush=True)
"#).unwrap();
    let run = |op: &str, n: &str| {
        let mut c = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"));
        c.env(
            "PATH",
            format!("{}:{}", base.display(), std::env::var("PATH").unwrap()),
        )
        .env("SHIM_DIR", base)
        .args(["library-batch", op, "--state"])
        .arg(&db)
        .args(["--workers", n]);
        if op == "start" {
            c.arg("--root").arg(&root);
        }
        c.stdout(Stdio::null()).spawn().unwrap()
    };
    let mut first = run("start", "4");
    wait_for(|| {
        count(&db, "SELECT count(*) FROM docs WHERE md_hash IS NOT NULL") == 6
            && count(&db, "SELECT count(*) FROM docs WHERE status='waiting'") > 0
    });
    first.kill().unwrap();
    first.wait().unwrap();
    let accepted = count(
        &db,
        "SELECT count(*) FROM questions WHERE labels IS NOT NULL",
    );
    let md_time = fs::metadata(root.join("book0.md"))
        .unwrap()
        .modified()
        .unwrap();
    fs::write(root.join("late.pdf"), b"not part of batch").unwrap();
    let mut second = run("resume", "1");
    wait_for(|| {
        count(
            &db,
            "SELECT count(*) FROM questions WHERE provider='clef' AND labels IS NOT NULL",
        ) == 6
    });
    second.kill().unwrap();
    second.wait().unwrap();
    assert!(
        count(
            &db,
            "SELECT count(*) FROM questions WHERE labels IS NOT NULL"
        ) >= accepted
    );
    fs::write(base.join("online"), "").unwrap();
    let mut last = run("resume", "6");
    wait_for(|| last_has_finished(&db));
    assert!(last.wait().unwrap().success());
    assert_eq!(
        count(
            &db,
            "SELECT count(*) FROM questions WHERE provider='clef' AND task='eligibility'"
        ),
        6
    );
    assert_eq!(count(&db, "SELECT count(*) FROM docs"), 6);
    assert_eq!(
        md_time,
        fs::metadata(root.join("book0.md"))
            .unwrap()
            .modified()
            .unwrap()
    );
    let report: Value =
        serde_json::from_slice(&fs::read(root.join("book0.5etools-report.json")).unwrap()).unwrap();
    let output = fs::read(root.join("book0.5etools.json")).unwrap();
    assert_eq!(report["generation"], rpg_source_select::digest(&output));
    let manifest: Value =
        serde_json::from_slice(&fs::read(root.join("current-documents.json")).unwrap()).unwrap();
    assert_eq!(manifest["documents"][0]["work_id"], "keep-this-id");
    assert_eq!(manifest["documents"][0]["status"], "published");
    assert_eq!(count(&db, "SELECT count(*) FROM generations"), 0);
    let next = base.join("new-batch");
    // A new batch keeps the newly discovered corrupt PDF as an exception,
    // and adopts all six verified publications without repeating model calls.
    let result = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"))
        .args(["library-batch", "start", "--state"])
        .arg(&next)
        .arg("--root")
        .arg(&root)
        .output()
        .unwrap();
    assert_eq!(result.status.code(), Some(1));
    assert_eq!(
        count(&next, "SELECT count(*) FROM docs WHERE status='done'"),
        6
    );
    assert_eq!(count(&next, "SELECT count(*) FROM questions"), 0);
}
fn last_has_finished(db: &Path) -> bool {
    count(db, "SELECT count(*) FROM docs WHERE status='done'") == 6
}

#[test]
fn pool_resizing_changes_simultaneous_claims_and_mount_loss_pauses_dispatch() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("library");
    fs::create_dir(&root).unwrap();
    for i in 0..8 {
        common::pdf(&root.join(format!("{i}.pdf")), "fixture", "", false);
    }
    let state = tmp.path().join("batch");
    // Hold extraction at pdfinfo. Children can never publish to the library.
    // A bounded wait also lets them terminate if the test process exits.
    let shim = tmp.path().join("pdfinfo");
    fs::write(&shim,"#!/bin/sh\ni=0\nwhile [ ! -e \"$GATE\" ] && [ $i -lt 100 ]; do sleep .05; i=$((i+1)); done\nexit 1\n").unwrap();
    fs::set_permissions(shim, fs::Permissions::from_mode(0o755)).unwrap();
    let gate = tmp.path().join("release");
    for (op, n) in [("start", 4), ("resume", 1), ("resume", 6)] {
        let mut cmd = Command::new(env!("CARGO_BIN_EXE_rpg-source-select"));
        cmd.args(["library-batch", op, "--state"])
            .arg(&state)
            .arg("--workers")
            .arg(n.to_string())
            .env("GATE", &gate)
            .env(
                "PATH",
                format!(
                    "{}:{}",
                    tmp.path().display(),
                    std::env::var("PATH").unwrap()
                ),
            );
        if op == "start" {
            cmd.arg("--root").arg(&root);
        }
        let mut child = cmd.stdout(Stdio::null()).spawn().unwrap();
        wait_for(|| count(&state, "SELECT count(*) FROM docs WHERE status='running'") == n);
        if n == 6 {
            let away = tmp.path().join("away");
            fs::rename(&root, &away).unwrap();
            fs::write(&gate, b"").unwrap();
            wait_for(|| {
                count(
                    &state,
                    "SELECT count(*) FROM progress WHERE name='share' AND value='waiting'",
                ) == 1
            });
            assert_eq!(
                count(&state, "SELECT count(*) FROM docs WHERE status='failed'"),
                0
            );
            fs::rename(away, &root).unwrap();
            assert_eq!(child.wait().unwrap().code(), Some(1));
        } else {
            child.kill().unwrap();
            child.wait().unwrap();
        }
    }
}
