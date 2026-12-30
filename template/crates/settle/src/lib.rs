//! Who pays whom, so that shared expenses are even.
//!
//! ```
//! use settle::{Expense, Payment, settle};
//!
//! let dinner = Expense { payer: "Ada".into(), cents: 3000, shared_by: vec!["Ada".into(), "Ben".into(), "Cy".into()] };
//! let taxi = Expense { payer: "Ben".into(), cents: 1000, shared_by: vec!["Ada".into(), "Ben".into()] };
//!
//! let pays = |from: &str, cents| Payment { from: from.into(), to: "Ada".into(), cents };
//! assert_eq!(settle(&[dinner, taxi]), [pays("Cy", 1000), pays("Ben", 500)]);
//! ```

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// What one person paid for several.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Expense {
    /// Who paid.
    pub payer: String,
    /// How much, in the smallest unit of the currency.
    pub cents: u32,
    /// Whom it was for, the payer too if they had a part. Whoever is named twice has two shares. An expense for nobody
    /// is the payer's own.
    pub shared_by: Vec<String>,
}

/// What one person gives to another.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Payment {
    /// Who gives.
    pub from: String,
    /// Who gets.
    pub to: String,
    /// How much, in the smallest unit of the currency.
    pub cents: u64,
}

/// The payments after which everybody has paid their share: always fewer than there are people, and the same ones for
/// the same expenses. No cent is lost: those that cannot be split go to whoever an expense names first.
#[must_use]
pub fn settle(expenses: &[Expense]) -> Vec<Payment> {
    let (mut gets, mut gives) = (Vec::new(), Vec::new());
    for (person, balance) in balances(expenses) {
        let side = if balance > 0 { &mut gets } else { &mut gives };
        side.push((person, balance.unsigned_abs()));
    }
    // The largest is last, where it is taken from; of equal ones the first by name.
    let by_size = |a: &(&str, u64), b: &(&str, u64)| a.1.cmp(&b.1).then(b.0.cmp(a.0));
    gets.sort_unstable_by(by_size);
    gives.sort_unstable_by(by_size);

    let mut payments = Vec::new();
    while let (Some((to, due)), Some((from, owed))) = (gets.last_mut(), gives.last_mut()) {
        let cents = (*due).min(*owed);
        if cents > 0 {
            payments.push(Payment { from: (*from).to_owned(), to: (*to).to_owned(), cents });
        }
        *due -= cents;
        *owed -= cents;
        if *due == 0 {
            gets.pop();
        }
        if *owed == 0 {
            gives.pop();
        }
    }
    payments
}

/// What everybody paid beyond their share, or less than it. The sum is zero.
fn balances(expenses: &[Expense]) -> BTreeMap<&str, i64> {
    let mut balances = BTreeMap::new();
    for Expense { payer, cents, shared_by } in expenses {
        let Ok(shares @ 1..) = u32::try_from(shared_by.len()) else { continue };
        *balances.entry(payer.as_str()).or_default() += i64::from(*cents);
        for (nth, person) in (0..shares).zip(shared_by) {
            let share = cents / shares + u32::from(nth < cents % shares);
            *balances.entry(person.as_str()).or_default() -= i64::from(share);
        }
    }
    balances
}
