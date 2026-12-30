//! The program: it reads what everybody paid and prints who pays whom.

use std::io::stdin;
use std::process::ExitCode;

use settle::{Expense, settle};

fn main() -> ExitCode {
    let expenses: Vec<Expense> = match serde_json::from_reader(stdin().lock()) {
        Ok(expenses) => expenses,
        Err(error) => {
            eprintln!("these are no expenses: {error}");
            return ExitCode::FAILURE;
        }
    };
    for payment in settle(&expenses) {
        println!("{} pays {} {}.{:02}", payment.from, payment.to, payment.cents / 100, payment.cents % 100);
    }
    ExitCode::SUCCESS
}
