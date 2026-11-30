use rpg_source_select::library_batch::Batch;
use std::fs;
#[test]
fn frozen_inventory_survives_resume_and_excludes_later_additions() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().join("library");
    fs::create_dir(&root).unwrap();
    fs::write(root.join("one.PDF"), b"fixture").unwrap();
    let db = temp.path().join("batch.sqlite");
    let batch = Batch::start(&root, &db).unwrap();
    assert_eq!(batch.total().unwrap(), 1);
    assert!(Batch::start(&root, &temp.path().join("other.sqlite")).is_err());
    drop(batch);
    fs::write(root.join("two.pdf"), b"fixture").unwrap();
    assert_eq!(Batch::resume(&db).unwrap().total().unwrap(), 1);
}

#[test]
fn non_utf8_same_names_and_collision_are_not_deduplicated() {
    use std::os::unix::ffi::OsStrExt;
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("root");
    for dir in ["a", "b"] {
        fs::create_dir_all(root.join(dir)).unwrap();
        fs::write(root.join(dir).join("x.pdf"), b"").unwrap();
    }
    fs::write(root.join("a/x.PDF"), b"").unwrap();
    fs::write(root.join(std::ffi::OsStr::from_bytes(b"x\xff.pdf")), b"").unwrap();
    let db = tmp.path().join("s");
    let batch = Batch::start(&root, &db).unwrap();
    assert_eq!(batch.total().unwrap(), 4);
    let conn = rusqlite::Connection::open(&db).unwrap();
    let failed: i64 = conn
        .query_row(
            "SELECT count(*) FROM docs WHERE error='destination collision'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(failed, 2);
}
