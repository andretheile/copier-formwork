cmake_minimum_required(VERSION 3.28)
project(area LANGUAGES CXX)

# The library that this crate is for. A new version needs its own hash.
include(FetchContent)
# Where build.rs looks for it.
set(CMAKE_INSTALL_LIBDIR lib)
set(CLIPPER2_UTILS OFF)
set(CLIPPER2_EXAMPLES OFF)
set(CLIPPER2_TESTS OFF)
# In the cache, where the library looks for this one.
set(CLIPPER2_USINGZ OFF CACHE STRING "")
FetchContent_Declare(
  clipper2
  URL https://github.com/AngusJohnson/Clipper2/archive/refs/tags/Clipper2_2.0.1.tar.gz
  URL_HASH SHA256=2a3693aceab4aed3e39b743e038d87701acc53cf05ed7b2013aab3e0aec5287e
  SOURCE_SUBDIR CPP
)
FetchContent_MakeAvailable(clipper2)
# What a newer compiler warns of in the library is not for this project to fix.
if(MSVC)
  # The library throws, and build.rs starts CMake without what lets it catch.
  target_compile_options(Clipper2 PRIVATE /WX- /EHsc)
else()
  target_compile_options(Clipper2 PRIVATE -Wno-error)
endif()
