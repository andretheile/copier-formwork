#pragma once

#include "rust/cxx.h"

// Made from src/lib.rs.
struct Outline;

double covered(rust::Slice<const Outline> outlines);
