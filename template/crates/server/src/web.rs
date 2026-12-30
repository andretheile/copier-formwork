//! The built web app.

use std::path::Path;

use axum::Router;
use axum::http::{HeaderValue, header::CACHE_CONTROL};
use tower_http::services::{ServeDir, ServeFile};
use tower_http::set_header::SetResponseHeaderLayer;

/// The files of `folder`, and its `index.html` for every address that only the page knows. What is missing in `assets/` is
/// missing: a page from before an update must not get HTML where it asks for a script.
pub(crate) fn routes(folder: &Path) -> Router {
    let page = ServeFile::new(folder.join("index.html"));
    // Browsers ask whether a file changed before they use their copy, or they would keep a page that names old assets.
    let ask_again = SetResponseHeaderLayer::overriding(CACHE_CONTROL, HeaderValue::from_static("no-cache"));
    Router::new().nest_service("/assets", ServeDir::new(folder.join("assets"))).fallback_service(ServeDir::new(folder).fallback(page)).layer(ask_again)
}
