//! How much ground outlines cover together.
//!
//! ```
//! let sheet = vec![(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)];
//! let half_over_it = vec![(1.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0)];
//! assert_eq!(area::covered(&[sheet, half_over_it]), Ok(3.0));
//! ```

use std::error::Error;
use std::fmt;

// The border to C++, and the one place with `unsafe` in it. `cxx` writes both sides, and turns what C++ throws into errors.
#[allow(unsafe_code, unreachable_pub)]
#[cxx::bridge]
mod cpp {
    struct Corner {
        x: f64,
        y: f64,
    }

    struct Outline {
        corners: Vec<Corner>,
    }

    unsafe extern "C++" {
        include!("area/src/area.h");
        fn covered(outlines: &[Outline]) -> Result<f64>;
    }
}

/// What is wrong with an outline, in words for whoever drew it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Refused(String);

impl fmt::Display for Refused {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for Refused {}

/// The area that the outlines cover together. Where they overlap counts once.
///
/// An outline is its corners in order, in either direction; the last one joins the first. One with a coordinate beyond a
/// million is refused.
pub fn covered(outlines: &[Vec<(f64, f64)>]) -> Result<f64, Refused> {
    let corners = |outline: &Vec<(f64, f64)>| outline.iter().map(|&(x, y)| cpp::Corner { x, y }).collect();
    let outlines: Vec<_> = outlines.iter().map(|outline| cpp::Outline { corners: corners(outline) }).collect();
    cpp::covered(&outlines).map_err(|error| Refused(error.what().to_owned()))
}
