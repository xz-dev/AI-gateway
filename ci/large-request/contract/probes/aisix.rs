// Include from the pinned proxy's skeleton_tests.rs in a disposable source tree.
#[test]
fn gateway_raw_contract() {
    use base64::Engine;
    let rows = std::fs::read_to_string(std::env::var("GATEWAY_CORPUS").unwrap()).unwrap();
    let spool = tempfile::tempdir().unwrap();
    std::fs::set_permissions(spool.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let mut seen = std::collections::HashSet::new();
    for line in rows.lines() {
        let row: Value = serde_json::from_str(line).unwrap();
        let name = row["name"].as_str().unwrap();
        assert!(seen.insert(name.to_owned()));
        let raw = base64::engine::general_purpose::STANDARD
            .decode(row["body_b64"].as_str().unwrap())
            .unwrap();
        let legacy = serde_json::from_slice::<Value>(&raw);
        for chunk in [1, 7, 65536] {
            let dir = spool.path().to_path_buf();
            let mut t = Tokenizer::new(65536, Box::new(move || SpoolFile::create(&dir, 0)));
            let ours = ingest_with(&mut t, &raw, chunk)
                .ok()
                .and_then(|(sk, store)| Some((serde_json::from_slice::<Value>(&sk).ok()?, store)));
            assert_eq!(legacy.is_ok(), ours.is_some(), "acceptance {name} {chunk}");
            if let (Ok(orig), Some((v, store))) = (&legacy, ours) {
                for _ in 0..2 {
                    let got = spliced(&store, serde_json::to_vec(&v).unwrap());
                    assert!(
                        got == serde_json::to_vec(orig).unwrap(),
                        "bytes {name} {chunk}"
                    );
                }
                if let Some(paths) = row["external"].as_array() {
                    let blobs = store.as_ref().map_or(0, |s| s.blobs.len());
                    assert_eq!(blobs, paths.len(), "placement {name} {chunk}");
                }
            }
        }
    }
    assert_eq!(seen.len(), 19);
}
