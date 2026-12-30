//! The API: turns requests into calls of the crates that know the rules. No rule stands here.

use std::path::PathBuf;

use axum::extract::State;
use axum::http::StatusCode;
use axum::routing::{any, get, post};
use axum::{Json, Router};
use serde_json::{Value, json};
use settle::{Expense, Payment};

pub(crate) fn routes(web: Option<PathBuf>) -> Router {
    Router::new()
        .route("/api/health", get(health))
        .route("/api/ready", get(ready).with_state(web))
        .route("/api/settle", post(settle))
        // Without these a mistyped address of the API would get the web app's page.
        .route("/api", any(nothing_here))
        .route("/api/", any(nothing_here))
        .route("/api/{*other}", any(nothing_here))
}

/// Whether the process answers at all. It asks nothing else, so that nobody restarts it because something beside it is down.
async fn health() -> Json<Value> {
    Json(json!({ "status": "ok" }))
}

/// Whether everything that it needs is there. A database is asked here too, once there is one.
async fn ready(State(web): State<Option<PathBuf>>) -> (StatusCode, Json<Value>) {
    match web {
        Some(folder) if !folder.join("index.html").is_file() => (StatusCode::SERVICE_UNAVAILABLE, Json(json!({ "status": "not ready", "missing": "web" }))),
        _ => (StatusCode::OK, Json(json!({ "status": "ok" }))),
    }
}

async fn settle(Json(expenses): Json<Vec<Expense>>) -> Json<Vec<Payment>> {
    Json(settle::settle(&expenses))
}

async fn nothing_here() -> (StatusCode, Json<Value>) {
    (StatusCode::NOT_FOUND, Json(json!({ "error": "there is nothing at this address" })))
}
