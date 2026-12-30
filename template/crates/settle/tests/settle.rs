//! What callers rely on. A test here sees only what is `pub`, so it holds the behaviour and not how it is reached.

use std::collections::BTreeMap;

use settle::{Expense, Payment, settle};

fn expense(payer: &str, cents: u32, shared_by: &[&str]) -> Expense {
    Expense { payer: payer.to_owned(), cents, shared_by: shared_by.iter().map(|&person| person.to_owned()).collect() }
}

fn payment(from: &str, to: &str, cents: u64) -> Payment {
    Payment { from: from.to_owned(), to: to.to_owned(), cents }
}

#[test]
fn a_cent_that_cannot_be_split_goes_to_whoever_is_named_first() {
    let paid = [expense("Ada", 100, &["Ben", "Cy", "Dee"])];
    assert_eq!(settle(&paid), [payment("Ben", "Ada", 34), payment("Cy", "Ada", 33), payment("Dee", "Ada", 33)]);
}

#[test]
fn whoever_is_named_twice_has_two_shares() {
    assert_eq!(settle(&[expense("Ada", 900, &["Ada", "Ben", "Ben"])]), [payment("Ben", "Ada", 600)]);
}

#[test]
fn nobody_pays_when_all_is_even() {
    assert_eq!(settle(&[]), []);
    assert_eq!(settle(&[expense("Ada", 500, &[])]), []);
    assert_eq!(settle(&[expense("Ada", 500, &["Ben"]), expense("Ben", 500, &["Ada"])]), []);
}

#[test]
fn the_largest_amounts_add_up() {
    let paid = vec![expense("Ada", u32::MAX, &["Ben"]); 1000];
    assert_eq!(settle(&paid), [payment("Ben", "Ada", u64::from(u32::MAX) * 1000)]);
}

/// Many groups made by a fixed rule, so that a failure is the same one every time.
#[test]
fn afterwards_everybody_has_paid_their_share() {
    const PEOPLE: [&str; 6] = ["Ada", "Ben", "Cy", "Dee", "Eli", "Fay"];
    let mut state = 1_u32;
    let mut next = |below: usize| {
        state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (state >> 16) as usize % below
    };
    for _ in 0..500 {
        let paid: Vec<_> = (0..next(12))
            .map(|_| {
                let shared_by: Vec<_> = (0..=next(5)).map(|_| PEOPLE[next(6)]).collect();
                expense(PEOPLE[next(6)], u32::try_from(next(10_000)).unwrap(), &shared_by)
            })
            .collect();
        let payments = settle(&paid);
        assert!(payments.len() < PEOPLE.len(), "{payments:?}");

        let mut spent: BTreeMap<&str, f64> = BTreeMap::new();
        let mut share: BTreeMap<&str, f64> = BTreeMap::new();
        for Expense { payer, cents, shared_by } in &paid {
            *spent.entry(payer).or_default() += f64::from(*cents);
            for person in shared_by {
                *share.entry(person).or_default() += f64::from(*cents) / shared_by.len() as f64;
            }
        }
        for Payment { from, to, cents } in &payments {
            *spent.entry(from).or_default() += *cents as f64;
            *spent.entry(to).or_default() -= *cents as f64;
        }
        // An expense that cannot be split evenly is off by less than a cent for each share.
        let shares: usize = paid.iter().map(|expense| expense.shared_by.len()).sum();
        for person in PEOPLE {
            let off = spent.get(person).unwrap_or(&0.0) - share.get(person).unwrap_or(&0.0);
            assert!(off.abs() < shares.max(1) as f64, "{person} is off by {off}: {paid:?}");
        }
    }
}
