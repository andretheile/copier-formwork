//! What the end-to-end test does not show: answers that no page asks for, and settings that are wrong.

use std::fs;
use std::path::Path;

use axum::Router;
use axum::body::Body;
use axum::http::{Request, StatusCode};
use http_body_util::BodyExt as _;
use server::{Settings, app};
use tempfile::TempDir;
use tower::ServiceExt as _;

fn api() -> Router {
    app(&Settings::read(|_| None).unwrap())
}

fn with_web(folder: &Path) -> Router {
    app(&Settings::read(|name| (name == "WEB_DIR").then(|| folder.display().to_string())).unwrap())
}

fn built_page() -> TempDir {
    let folder = TempDir::new().unwrap();
    fs::write(folder.path().join("index.html"), "<title>page</title>").unwrap();
    fs::create_dir(folder.path().join("assets")).unwrap();
    folder
}

async fn answer(app: Router, request: Request<Body>) -> (StatusCode, String) {
    let response = app.oneshot(request).await.unwrap();
    let status = response.status();
    let body = response.into_body().collect().await.unwrap().to_bytes();
    (status, String::from_utf8(body.to_vec()).unwrap())
}

async fn get(app: Router, path: &str) -> (StatusCode, String) {
    answer(app, Request::get(path).body(Body::empty()).unwrap()).await
}

fn ok(body: &str) -> (StatusCode, String) {
    (StatusCode::OK, body.to_owned())
}

#[tokio::test]
async fn it_says_that_it_is_well_and_ready() {
    assert_eq!(get(api(), "/api/health").await, ok(r#"{"status":"ok"}"#));
    assert_eq!(get(api(), "/api/ready").await, ok(r#"{"status":"ok"}"#));
}

#[tokio::test]
async fn it_is_well_but_not_ready_without_the_page_it_was_given() {
    let empty = TempDir::new().unwrap();
    assert_eq!(get(with_web(empty.path()), "/api/health").await.0, StatusCode::OK);
    let not_ready = (StatusCode::SERVICE_UNAVAILABLE, r#"{"missing":"web","status":"not ready"}"#.to_owned());
    assert_eq!(get(with_web(empty.path()), "/api/ready").await, not_ready);
}

#[tokio::test]
async fn an_expense_of_less_than_nothing_is_refused() {
    let request = Request::post("/api/settle").header("content-type", "application/json");
    let request = request.body(Body::from(r#"[{"payer":"Ada","cents":-1,"shared_by":["Ben"]}]"#)).unwrap();
    assert_eq!(answer(api(), request).await.0, StatusCode::UNPROCESSABLE_ENTITY);
}

#[tokio::test]
async fn the_page_answers_for_the_addresses_it_knows_itself() {
    let folder = built_page();
    assert_eq!(get(with_web(folder.path()), "/groups/7").await, ok("<title>page</title>"));
}

#[tokio::test]
async fn what_is_missing_does_not_look_like_the_page() {
    let folder = built_page();
    for path in ["/api/nope", "/api", "/api/", "/assets/old.js"] {
        assert_eq!(get(with_web(folder.path()), path).await.0, StatusCode::NOT_FOUND, "{path}");
    }
}

#[tokio::test]
async fn files_beside_the_page_stay_unseen() {
    let folder = built_page();
    fs::create_dir(folder.path().join("web")).unwrap();
    fs::write(folder.path().join("web/index.html"), "<title>page</title>").unwrap();
    fs::write(folder.path().join("secret"), "secret").unwrap();
    for path in ["/../secret", "/%2e%2e/secret", "/..%2fsecret", "/assets/..%2f..%2fsecret"] {
        let (_, body) = get(with_web(&folder.path().join("web")), path).await;
        assert!(!body.contains("secret"), "{path}: {body}");
    }
}

#[test]
fn a_wrong_setting_is_named() {
    let wrong = Settings::read(|name| (name == "PORT").then(|| "eighty".to_owned())).unwrap_err();
    assert_eq!(wrong.to_string(), "PORT must be a port number, got \"eighty\"");
}
