use std::{fs, process::Command};
#[test]
fn empty_batch_has_stable_status_and_rejects_zero_workers() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("library");
    fs::create_dir(&root).unwrap();
    let db = tmp.path().join("state");
    let cli = || Command::new(env!("CARGO_BIN_EXE_rpg-source-select"));
    assert!(
        cli()
            .args(["library-batch", "start", "--root"])
            .arg(&root)
            .arg("--state")
            .arg(&db)
            .status()
            .unwrap()
            .success()
    );
    assert!(
        !cli()
            .args(["library-batch", "resume", "--workers", "0", "--state"])
            .arg(&db)
            .status()
            .unwrap()
            .success()
    );
    let out = cli()
        .args(["library-batch", "status", "--state"])
        .arg(&db)
        .output()
        .unwrap();
    assert!(out.status.success());
    let status: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    assert_eq!(status["total"], 0);
    assert_eq!(status["phase"], "complete");
}
