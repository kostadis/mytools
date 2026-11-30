use rpg_markdown_5etools::{assemble, inventory, verify};
#[test]
fn decoded_utf8_and_empty_pages_survive_and_mutation_is_detected() {
    let input = "---\ngenerator: \"rpg-library-batch\"\n---\n\n[Source PDF](x.pdf)\n\n## PDF page 1\n\n<pre>\ncafé &amp; wizards\n\nSecond passage\n</pre>\n\n## PDF page 2\n\n<pre>\n</pre>\n";
    let pages = inventory(input);
    assert_eq!(pages.len(), 2);
    assert_eq!(pages[0], "café & wizards\n\nSecond passage\n");
    let (mut doc, map) = assemble(&pages, &Default::default(), "BOOK1", "Example", "book");
    assert!(verify(&doc, &map, &pages, "book").is_ok());
    doc["bookData"][0]["data"][0]["entries"][0] = serde_json::json!("lost");
    assert!(verify(&doc, &map, &pages, "book").is_err());
}

#[test]
fn renderer_metacharacters_remain_visible_source_text() {
    let pages = vec!["Literal {@b word}, <tag>, &amp;".into()];
    let (doc, map) = assemble(&pages, &Default::default(), "T", "Example", "book");
    assert_eq!(
        doc["bookData"][0]["data"][0]["entries"][0],
        "Literal &#123;@b word}, &lt;tag&gt;, &amp;amp;"
    );
    verify(&doc, &map, &pages, "book").unwrap();
}
