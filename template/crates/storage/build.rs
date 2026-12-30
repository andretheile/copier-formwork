//! A new file in `migrations/` changes this crate, and Cargo would not notice it by itself.

fn main() {
    println!("cargo:rerun-if-changed=migrations");
}
