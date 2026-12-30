use std::error::Error;
use std::fmt;
use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::path::PathBuf;

/// What the operator set.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Settings {
    /// Where it listens.
    pub address: SocketAddr,
    /// The folder of the built web app. Without one there is only the API.
    pub web: Option<PathBuf>,
}

/// Which setting is wrong, and why. The server does not start with it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Wrong(String);

impl fmt::Display for Wrong {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for Wrong {}

impl Settings {
    /// Reads `HOST` (127.0.0.1), `PORT` (8000) and `WEB_DIR` (none) through `get`. One that is empty counts as not set.
    pub fn read(get: impl Fn(&str) -> Option<String>) -> Result<Self, Wrong> {
        let get = |name| get(name).filter(|value| !value.is_empty());
        let host = match get("HOST") {
            Some(host) => host.parse().map_err(|_| Wrong(format!("HOST must be an IP address, got \"{host}\"")))?,
            None => IpAddr::V4(Ipv4Addr::LOCALHOST),
        };
        let port = match get("PORT") {
            Some(port) => port.parse().map_err(|_| Wrong(format!("PORT must be a port number, got \"{port}\"")))?,
            None => 8000,
        };
        Ok(Self { address: SocketAddr::new(host, port), web: get("WEB_DIR").map(PathBuf::from) })
    }
}
