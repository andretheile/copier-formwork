#include "area/src/area.h"

#include <clipper2/clipper.h>

#include <cmath>
#include <stdexcept>
#include <utility>

#include "area/src/lib.rs.h"

namespace c2 = Clipper2Lib;

namespace {

// Clipper counts in whole numbers. These two leave it room for both ends.
constexpr double kFarthest = 1e6;
constexpr int kDecimals = 6;

c2::PathD Path(const Outline& outline) {
  c2::PathD path;
  path.reserve(outline.corners.size());
  for (const auto& [x, y] : outline.corners) {
    // Asked this way round, so that what is not a number is refused too.
    if (!(std::abs(x) <= kFarthest && std::abs(y) <= kFarthest)) {
      throw std::invalid_argument("a coordinate must be a number from -1000000 to 1000000");
    }
    path.emplace_back(x, y);
  }
  return path;
}

}  // namespace

double covered(rust::Slice<const Outline> outlines) {
  c2::PathsD all;
  for (const Outline& outline : outlines) {
    // Each on its own first: two that run in opposite directions would cancel each other out.
    for (c2::PathD& path : c2::Union({Path(outline)}, c2::FillRule::NonZero, kDecimals)) {
      all.push_back(std::move(path));
    }
  }
  return c2::Area(c2::Union(all, c2::FillRule::NonZero, kDecimals));
}
