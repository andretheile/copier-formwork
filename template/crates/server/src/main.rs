//! The program: without an argument it runs the server, and with `healthy` it asks the one that runs here whether it is
//! well, for an image that has no other program to ask with.

use std::error::Error;
use std::io::{Read as _, Write as _};
use std::net::{Ipv4Addr, SocketAddr, TcpStream};
use std::process::ExitCode;
use std::time::Duration;

use server::{Settings, app};
use tokio::net::TcpListener;
use tokio::signal::unix::{SignalKind, signal};

fn main() -> ExitCode {
    let done = Settings::read(|name| std::env::var(name).ok()).map_err(Into::into).and_then(|settings| match std::env::args().nth(1).as_deref() {
        None => run(&settings),
        Some("healthy") => healthy(settings.address),
        Some(other) => Err(format!("\"{other}\" is not a command; there is only \"healthy\"").into()),
    });
    match done {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}

#[tokio::main]
async fn run(settings: &Settings) -> Result<(), Box<dyn Error>> {
    let (mut asked, mut interrupted) = (signal(SignalKind::terminate())?, signal(SignalKind::interrupt())?);
    let listener = TcpListener::bind(settings.address).await.map_err(|error| format!("cannot listen on {}: {error}", settings.address))?;
    println!("listening on http://{}", listener.local_addr()?);
    let stopped = async move {
        tokio::select! {
            _ = asked.recv() => {}
            _ = interrupted.recv() => {}
        }
    };
    axum::serve(listener, app(settings)).with_graceful_shutdown(stopped).await?;
    Ok(())
}

fn healthy(mut address: SocketAddr) -> Result<(), Box<dyn Error>> {
    if address.ip().is_unspecified() {
        address.set_ip(Ipv4Addr::LOCALHOST.into());
    }
    let patience = Duration::from_secs(3);
    let mut server = TcpStream::connect_timeout(&address, patience)?;
    server.set_read_timeout(Some(patience))?;
    server.write_all(b"GET /api/health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")?;
    let mut answer = [0; 12];
    server.read_exact(&mut answer)?;
    if answer == *b"HTTP/1.1 200" { Ok(()) } else { Err("the server is not well".into()) }
}
