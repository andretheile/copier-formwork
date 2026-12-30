# How a page looks and speaks

For everybody who changes what people see. Read it before, and look at the page after. In doubt, take something away.

## Words

- Write what a person needs to act, and delete the rest. What only some need goes into a tooltip or the documentation.
- Call one thing by one word, on every page, and by a word that the user knows. Names from the code stay in the code.
- Say each fact once on a page.
- A field has one label. A second text beside it only says what is wrong.
- A button says what it does: "Add expense", not "Submit".
- Write plain sentences: no slogans, no words in capitals, no numbers as decoration, no words strung together with `·` or `|`.
- Monospace is for what a machine reads or wrote.

## What to show

- Show a number, a time or a badge only when somebody acts on it. A badge marks an exception.
- Hide what does not apply. An empty list explains itself only when the person can fill it from there.
- A color means something, and the same everywhere. Glows, gradients and ornamental icons mean nothing.
- Group with space first, then with a line. A box inside a box is one box too many.

## Where it stands

- What belongs together is close together, with more space between the groups. A control is next to what it changes.
- One thing stands out in each view, and one button is filled: the next step.
- The main thing is visible without scrolling on a small laptop, 1440 × 800. On a phone, 375 wide, nothing is cut off; an end-to-end test looks at the first page.
- Things of one kind have one size and line up.
- Nothing jumps. Keep room for what loads or goes wrong, and mark what is selected with color, not with bolder letters.

## How it behaves

- Where a row can be clicked, all of it can, and it shows that before the pointer is there.
- A long list starts with its first entries and "Show more".
- While something loads, one placeholder has the shape of the result. "Nothing here" appears only when that is known.
- A dialog does not open another one.
- The tab or filter that a person chose is in the address, so that a reload and a shared link keep it.
- Everything works from the keyboard, and has a name that can be read out. The end-to-end tests find things by that name too.

## Changing it

- Use the component that is there, and change every page that has it in the same way.
- Before a large redesign, draw about three options that differ in structure, and let the human choose one.
- Look at a picture of the page in both widths before you show it. Then take away more.
- What leaves the page leaves the code too: its styles, its fields in the API, its tests.
