//! What the server answers over HTTP: the API under `/api`, and the web app on every other path.

mod api;
mod settings;
mod web;

use axum::Router;

pub use settings::{Settings, Wrong};

/// Everything the server answers.
pub fn app(settings: &Settings) -> Router {
    let api = api::routes(settings.web.clone());
    match &settings.web {
        Some(folder) => api.merge(web::routes(folder)),
        None => api,
    }
}
