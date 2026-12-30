//! The log: a line for each request, in the words of the routes and not of whoever asks.

use std::time::Instant;

use axum::extract::{MatchedPath, Request};
use axum::http::{Method, StatusCode};
use axum::middleware::Next;
use axum::response::Response;

/// Why a request failed. A handler adds it to its answer, and only the log shows it.
#[derive(Clone)]
pub(crate) struct Reason(pub(crate) String);

/// Something asks these every few seconds. Only a bad answer is worth a line.
const QUIET: [&str; 2] = ["/api/health", "/api/ready"];

/// Writes the line once there is an answer.
pub(crate) async fn requests(request: Request, next: Next) -> Response {
    let mut line = Line { begin: Instant::now(), method: request.method().clone(), route: request.extensions().get().cloned(), answer: None };
    let answer = next.run(request).await;
    line.answer = Some((answer.status(), answer.extensions().get().cloned()));
    answer
}

struct Line {
    begin: Instant,
    method: Method,
    route: Option<MatchedPath>,
    answer: Option<(StatusCode, Option<Reason>)>,
}

impl Line {
    /// The route, such as `/api/groups/{group}`, and never the address itself: that can hold what nobody else may read.
    /// An address outside the API is a `*`.
    fn path(&self) -> &str {
        self.route.as_ref().map(MatchedPath::as_str).filter(|path| path.starts_with("/api")).unwrap_or("*")
    }
}

/// It is written when it goes, so there is one too when nobody waited for the answer or the handler panicked.
impl Drop for Line {
    fn drop(&mut self) {
        let (method, path, ms) = (&self.method, self.path(), self.begin.elapsed().as_millis());
        let Some((status, reason)) = &self.answer else {
            tracing::warn!(%method, %path, ms, "request without an answer");
            return;
        };
        let code = status.as_u16();
        if let Some(Reason(reason)) = reason {
            tracing::error!(%method, %path, status = code, ms, reason, "request");
        } else if status.is_server_error() {
            tracing::error!(%method, %path, status = code, ms, "request");
        } else if !QUIET.contains(&path) {
            tracing::info!(%method, %path, status = code, ms, "request");
        }
    }
}
