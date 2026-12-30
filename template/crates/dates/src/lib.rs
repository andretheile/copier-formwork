//! Which day somebody meant with their words, such as "vor drei Tagen".
//!
//! `workers/dates` works it out, a program in Python, because the library that knows so many languages is in Python.
//! Only this crate knows that: where the program is, how to ask it, and how long to wait.

use std::error::Error;
use std::fmt;
use std::iter::successors;
use std::time::Duration;

use jiff::civil::Date;
use serde::{Deserialize, Serialize};

/// Longer than this nobody waits for a day.
const PATIENCE: Duration = Duration::from_secs(5);

/// What somebody said.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Question {
    /// Their words, in most languages.
    pub words: String,
    /// Which day it is where they are.
    pub today: Date,
}

/// Understands days in words. A copy costs nothing.
#[derive(Clone, Debug)]
pub struct Dates {
    worker: reqwest::Client,
    address: String,
}

/// Nobody can tell at the moment. It says why, for the log.
#[derive(Debug)]
pub struct Away(String);

impl Dates {
    /// With the worker at this address, such as `http://127.0.0.1:8001`. It may start later, and end and come back.
    #[must_use]
    pub fn at(address: &str) -> Self {
        // It is beside this program, never behind a proxy.
        let worker = reqwest::Client::builder().no_proxy().timeout(PATIENCE).build().expect("nothing in this can fail");
        Self { worker, address: format!("{}/meant", address.trim_end_matches('/')) }
    }

    /// The day that they meant, or `None` when their words are no day. One without a year is the last one before today.
    pub async fn meant(&self, question: &Question) -> Result<Option<Date>, Away> {
        #[derive(Deserialize)]
        struct Answer {
            day: Option<Date>,
        }
        let answer = self.worker.post(&self.address).json(question).send().await?.error_for_status()?;
        Ok(answer.json::<Answer>().await?.day)
    }
}

impl From<reqwest::Error> for Away {
    fn from(error: reqwest::Error) -> Self {
        let causes = successors(error.source(), |&cause| cause.source());
        Self(causes.fold(error.to_string(), |told, cause| format!("{told}: {cause}")))
    }
}

impl fmt::Display for Away {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "the worker for dates is away: {}", self.0)
    }
}

impl Error for Away {}
