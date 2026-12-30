//! The library as another program uses it. Cargo compiles this file as a crate of its own, which sees only what is `pub`.

#[test]
fn a_program_learns_what_two_sheets_cover() {
    let sheet = vec![(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)];
    let half_over_it = sheet.iter().map(|&(x, y)| (x + 1.0, y)).collect();
    assert_eq!(area::covered(&[sheet, half_over_it]).unwrap(), 3.0);

    let refused = area::covered(&[vec![(0.0, 0.0), (1e9, 0.0), (0.0, 1.0)]]).unwrap_err();
    assert!(refused.to_string().contains("1000000"), "{refused}");
}
