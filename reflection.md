# PawPal+ Project Reflection

## 1. System Design

**a. Initial design**

My first UML broke the app into a few small classes, each with one job. `Owner` holds
the person and their pets, `Pet` holds the animal's info, and `OwnerPreferences` holds
the constraints like time available, preferred start time, and blackout windows. `Task`
is a single care item (title, duration, priority, category). `ScheduledTask` is a task
once it has a start and end time, plus a short reason for why it got picked. `DailyPlan`
is the finished result: what got scheduled, what got skipped, and the total minutes.
`Scheduler` is the brain that takes tasks plus preferences and builds the plan. I also
made three enums, `Species`, `Priority`, and `Category`, so those values stay fixed
instead of being loose strings.

**b. Design changes**

Yes, it changed a bit once I started implementing. The biggest one was splitting the
scheduling work into smaller methods instead of one big `build_plan`. I ended up pulling
out `sort_tasks`, `fits`, and `resolve_conflicts` as their own methods, plus a private
helper for pushing tasks past blackout windows. That made each piece easy to test on its
own instead of only being able to test the whole plan at once.

---

## 2. Scheduling Logic and Tradeoffs

**a. Constraints and priorities**

The scheduler looks at the time available (a total minute budget), each task's priority,
each task's duration, a preferred start time, and blackout windows where nothing is
allowed to run. There's also an optional setting to group tasks by category. I decided
time and priority mattered most, because the whole point is a busy owner who can't do
everything, so the app has to make sure the important stuff happens first and the
low-priority stuff drops off when the day runs out.

**b. Tradeoffs**

The main tradeoff is that I used a greedy approach instead of trying to find the
mathematically perfect schedule. It sorts by priority (shortest duration breaks ties)
and places tasks one by one until the time runs out. That means it won't always pack the
day as tightly as possible, but it's simple, fast, and easy to explain, which matters
here because the app also tells the owner *why* it made each choice. For planning a pet's
day, predictable and understandable beats optimal.

A second tradeoff is in `detect_time_conflicts`: it only flags tasks that share the exact
same `fixed_time` (an exact string/minute match), not tasks whose *durations* overlap. So
a 30-minute vet visit at 12:00 and a walk at 12:15 won't be caught, even though they
collide in real life. I chose the exact-match version on purpose: it's lightweight, it
just groups tasks by their start time and returns a plain warning string instead of
raising, and it's easy for the owner to understand ("two things booked at 12:00"). A full
interval-overlap check would be more correct but heavier, and `resolve_conflicts` already
handles pushing overlapping *scheduled* tasks apart — so this method stays a quick,
non-crashing heads-up rather than a second scheduling engine.

---

## 3. AI Collaboration

**a. How you used AI**

I used AI as a pair-programming partner and worked in small steps: UML first, then class
stubs, then filling in one method at a time, then tests, then wiring it into the Streamlit
UI. The prompts that worked best were specific ones tied to a single step, like "implement
just this method" or "add a test for the blackout case," instead of asking it to build the
whole thing at once. Going increment by increment kept me in control and let me actually
follow what the code was doing.

**b. Judgment and verification**

There was a point where the AI was about to overwrite my finished `pawpal_system.py` with
empty class skeletons because I asked for a skeleton without thinking about the fact that
the real code was already done. It caught that it would wipe out working, tested code and
stopped to ask instead of just doing it, and I agreed to put the skeleton in a separate
file. I also turned down a suggestion to add an extra doc file I didn't need. The main way
I verified anything the AI wrote was the test suite: if the tests still passed after a
change (the suite grew to 40 tests), I trusted it, and if I wasn't sure about the logic
I'd read through the method myself.

---

## 3b. AI Strategy

**a. Which AI features were most effective**

The most useful features were the ones that kept the AI grounded in *my* actual code
instead of guessing. Attaching the real files (`pawpal_system.py`, `main.py`, `app.py`) so
it answered against my implementation rather than a generic template was the biggest one —
for example, when I asked which edge cases mattered, it pointed at specific line numbers
(the exact-string conflict check, the 24-occurrence cap) instead of listing textbook
cases. Running the test suite after each change was the second: a fast green/red signal
meant I could accept a change in seconds or catch a regression immediately. Small,
single-method prompts were far more effective than "build the scheduler."

**b. A suggestion I rejected or modified**

When I asked for a fresh test suite, the AI's first instinct could have been to generate a
new set of tests from scratch — but it checked first, found I already had a passing suite
covering all three required categories, and instead added only the *missing* edge cases on
top rather than duplicating what existed. I also modified how conflict warnings surface in
the UI: rather than dumping every conflict into one block, I split the same-time
double-booking (something only I can resolve) from the planner's own adjustments
(informational), so the owner knows which warnings need a decision. And earlier I declined
an extra standalone doc file that would have just added clutter.

**c. How separate chat sessions per phase helped**

Keeping a session per phase (design → logic → tests → UI/polish) kept each conversation
focused on one goal, so context didn't get muddled between "what's the data model" and
"why is this test red." It also made it obvious where a phase's decisions lived when I came
back to them — the testing session held the reasoning about edge cases, the UI session held
the conflict-presentation decision — instead of one giant thread I'd have to scroll.

**d. Being the "lead architect"**

The main lesson is that the AI is a fast, knowledgeable builder, but the architecture calls
are mine. It's happy to generate whatever I ask for, so the value is in *what* I ask and in
checking the result — keeping logic out of the UI, deciding the greedy-vs-optimal tradeoff,
choosing the lightweight conflict check on purpose, and verifying everything against tests.
When I gave clear direction and verified with the suite, the collaboration was excellent;
the moments that needed me most were the judgment calls the AI couldn't make for me.

---

## 4. Testing and Verification

**a. What you tested**

I tested the parts that make or break the schedule: priority scoring and sort order,
keeping categories together when grouping is on, the time budget skipping low-priority
tasks when time runs out, tasks getting placed back-to-back with no overlap, blackout
windows pushing a task's start later, conflict resolution, the explanation and table
output, and simple stuff like adding a pet and handling an empty task list. These mattered
because they're the exact rules the owner is trusting the app to follow, so if any of them
break the plan is wrong.

**b. Confidence**

I'm confident it works for normal cases and most edge cases: all 40 tests pass and the
logic is split into small pieces I could check individually. The suite now covers the
sharp edges too — the exact-string conflict limitation, the `interval_hours` × `frequency`
interaction, the 24-occurrence cap, and the exact-budget boundary. If I had more time I'd
test the remaining messy cases: overlapping blackout windows, a single task longer than the
whole budget, and times that wrap past midnight.

---

## 5. Reflection

**a. What went well**

I'm most happy with the clean separation between the logic and the UI. All the scheduling
lives in `pawpal_system.py` with no Streamlit in it, and `app.py` just wires the UI to
those methods. That made the logic easy to test and would make it easy to reuse if I ever
wanted a different front end.

**b. What you would improve**

Recurring tasks now work in both directions — `expand_recurring` fans out an intra-day
interval and `next_occurrence` / `mark_task_complete` carry a task across days — so the
`recurring` flag actually does something. The next thing I'd tackle is planning across a
full week rather than a single day, and a smarter packing strategy that fits tasks into
blackout gaps instead of always pushing later. I'd also upgrade `detect_time_conflicts`
from an exact-time match to a real duration-overlap check.

**c. Key takeaway**

The biggest thing I learned is that designing the model first with UML made the whole
build way smoother, once the classes and responsibilities were clear, implementing and
testing was mostly filling in the blanks. And working with AI is only as good as your
judgment: it's fast, but I still had to verify everything with tests and step in when a
suggestion would've broken something.
