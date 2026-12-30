//! The library as another program uses it. Cargo compiles this file as a crate of its own, which sees only what is `pub`.

use settle::{Expense, settle};

#[test]
fn after_a_trip_everybody_learns_whom_to_pay() {
    let group = ["Ada", "Ben", "Cy", "Dee"];
    let paid = [("Ada", 24_000, &group[..]), ("Ben", 5_000, &group[1..3]), ("Cy", 1_001, &group[..2]), ("Ada", 750, &group[3..])];
    let expenses = paid.map(|(payer, cents, shared_by)| Expense { payer: payer.to_owned(), cents, shared_by: shared_by.iter().map(|&person| person.to_owned()).collect() });

    let payments: Vec<_> = settle(&expenses).into_iter().map(|payment| format!("{} pays {} {}", payment.from, payment.to, payment.cents)).collect();
    assert_eq!(payments, ["Cy pays Ada 7499", "Dee pays Ada 6750", "Ben pays Ada 4000"]);
}
