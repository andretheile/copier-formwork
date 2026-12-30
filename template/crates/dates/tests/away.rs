//! What happens without the worker. What it understands is in `workers/dates/tests`, and that both fit together in the
//! end-to-end test.

use std::io::{Read as _, Write as _};
use std::net::TcpListener;
use std::thread;

use dates::{Dates, Question};

fn question() -> Question {
    Question { words: "yesterday".to_owned(), today: "2026-03-02".parse().unwrap() }
}

#[tokio::test]
async fn it_says_so_when_nobody_is_there() {
    let free = TcpListener::bind("127.0.0.1:0").unwrap().local_addr().unwrap();
    let away = Dates::at(&format!("http://{free}")).meant(&question()).await.unwrap_err();
    assert!(away.to_string().contains("refused"), "{away}");
}

#[tokio::test]
async fn it_says_so_when_the_answer_makes_no_sense() {
    let worker = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = format!("http://{}", worker.local_addr().unwrap());
    thread::spawn(move || {
        for answer in ["HTTP/1.1 500 Oh\r\ncontent-length: 0\r\n\r\n", "HTTP/1.1 200 OK\r\ncontent-length: 4\r\n\r\nwhat"] {
            let (mut asked, _) = worker.accept().unwrap();
            let _ = asked.read(&mut [0; 1024]).unwrap();
            asked.write_all(answer.replace("\r\n\r\n", "\r\nconnection: close\r\n\r\n").as_bytes()).unwrap();
        }
    });
    let dates = Dates::at(&address);
    assert!(dates.meant(&question()).await.unwrap_err().to_string().contains("500"));
    assert!(dates.meant(&question()).await.unwrap_err().to_string().contains("expected value"));
}
