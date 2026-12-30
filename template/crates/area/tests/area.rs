//! The many cases of the rule: what overlaps counts once, whichever way round it is drawn.

use area::covered;

type Outline = Vec<(f64, f64)>;

fn square() -> Outline {
    vec![(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
}

fn right_half_over_it() -> Outline {
    vec![(1.0, 0.0), (3.0, 0.0), (3.0, 2.0), (1.0, 2.0)]
}

fn turned(mut outline: Outline) -> Outline {
    outline.reverse();
    outline
}

#[test]
fn ground_counts_once() {
    let crossed = vec![(0.0, 0.0), (2.0, 2.0), (2.0, 0.0), (0.0, 2.0)];
    let too_few_corners = vec![(0.0, 0.0), (1.0, 1.0)];
    for (outlines, area) in [
        (vec![square()], 4.0),
        (vec![square(), square()], 4.0),
        (vec![square(), right_half_over_it()], 6.0),
        (vec![square(), turned(right_half_over_it())], 6.0),
        (vec![crossed.clone()], 2.0),
        (vec![crossed, square()], 4.0),
        (vec![too_few_corners, vec![]], 0.0),
        (vec![], 0.0),
    ] {
        let covered = covered(&outlines).unwrap();
        assert!((covered - area).abs() < 1e-6, "{outlines:?} cover {covered}");
    }
}

#[test]
fn a_corner_that_cannot_be_counted_with_is_refused() {
    for corner in [(f64::NAN, 0.0), (0.0, f64::INFINITY), (1e7, 0.0)] {
        let refused = covered(&[square(), vec![(0.0, 0.0), corner, (1.0, 1.0)]]).unwrap_err();
        assert!(refused.to_string().contains("1000000"), "{refused}");
    }
}
