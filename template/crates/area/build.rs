//! Builds the C++ library with CMake, and then what stands between it and Rust.

fn main() {
    let library = cmake::Config::new(".").profile("Release").build();
    let headers = library.join("include");
    cxx_build::bridge("src/lib.rs")
        .file("src/area.cpp")
        .std("c++20")
        .include(&headers)
        // What a newer compiler warns of in the library is not for this project to fix, but its own warnings are.
        .flag_if_supported(format!("-isystem{}", headers.display()))
        // The same for Microsoft's compiler, which also leaves out exceptions unless it is asked for them.
        .flag_if_supported("/external:anglebrackets")
        .flag_if_supported("/external:W0")
        .flag_if_supported("/EHsc")
        .warnings_into_errors(true)
        .compile("area");
    println!("cargo::rustc-link-search=native={}", library.join("lib").display());
    println!("cargo::rustc-link-lib=static=Clipper2");
    for source in ["CMakeLists.txt", "src/area.cpp", "src/area.h"] {
        println!("cargo::rerun-if-changed={source}");
    }
}
