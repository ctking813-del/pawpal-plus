from datetime import date

import streamlit as st

from pawpal_system import (
    Category,
    Owner,
    OwnerPreferences,
    Pet,
    Priority,
    Scheduler,
    Species,
    Task,
)

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")

st.title("🐾 PawPal+")
st.caption("Plan your pet's care day around the time and priorities you set.")

# --- Owner + pet info ----------------------------------------------------------

st.subheader("Owner & Pet")
col_o, col_p, col_s = st.columns(3)
with col_o:
    owner_name = st.text_input("Owner name", value="Jordan")
with col_p:
    pet_name = st.text_input("Pet name", value="Mochi")
with col_s:
    species = st.selectbox("Species", [s.value for s in Species])

# Keep one Owner in the session "vault" so pets persist across reruns instead of
# being rebuilt each time. Streamlit re-runs this whole script on every
# interaction, so only create the Owner when its key isn't already present.
if "owner" not in st.session_state:
    st.session_state.owner = Owner(owner_name)
owner = st.session_state.owner
owner.name = owner_name  # stay in sync with the text input

if st.button("Add pet"):
    owner.add_pet(Pet(pet_name, Species(species)))

if owner.pets:
    st.caption("Pets this session: " + ", ".join(p.name for p in owner.pets))

# --- Constraints / preferences -------------------------------------------------

st.subheader("Constraints")
col_t, col_start, col_group = st.columns(3)
with col_t:
    available_minutes = st.number_input(
        "Time available (min)", min_value=5, max_value=720, value=120, step=5
    )
with col_start:
    preferred_start = st.text_input("Preferred start (HH:MM)", value="08:00")
with col_group:
    group_by_category = st.checkbox("Group by category", value=False)

blackout_raw = st.text_input(
    "Blackout windows (comma-separated HH:MM-HH:MM)",
    value="",
    help="Times no task may run, e.g. '12:00-13:00, 17:00-17:30'.",
)

# --- Tasks ---------------------------------------------------------------------

st.subheader("Tasks")
st.caption("Add the care tasks you want PawPal+ to fit into the day.")

if "tasks" not in st.session_state:
    st.session_state.tasks = []

col1, col2, col3, col4 = st.columns(4)
with col1:
    task_title = st.text_input("Task title", value="Morning walk")
with col2:
    duration = st.number_input("Duration (min)", min_value=1, max_value=240, value=20)
with col3:
    priority = st.selectbox("Priority", [p.value for p in Priority], index=2)
with col4:
    category = st.selectbox("Category", [c.value for c in Category])

col5, col6, col7 = st.columns(3)
with col5:
    pet_choices = [p.name for p in owner.pets] or [pet_name]
    task_pet = st.selectbox("For pet", pet_choices)
with col6:
    fixed_time = st.text_input(
        "Fixed time (HH:MM)", value="", help="Leave blank for a flexible task; set for appointments."
    )
with col7:
    interval_hours = st.number_input(
        "Recurs every (h)", min_value=0.0, max_value=24.0, value=0.0, step=1.0,
        help="0 = one-off. E.g. 8 = meds every 8 hours across the day.",
    )

if st.button("Add task"):
    st.session_state.tasks.append(
        {
            "title": task_title,
            "duration_minutes": int(duration),
            "priority": priority,
            "category": category,
            "pet": task_pet,
            "fixed_time": fixed_time.strip(),
            "interval_hours": float(interval_hours),
            "completed": False,
        }
    )

if st.session_state.tasks:
    st.write("Current tasks:")
    # One row per task with a Done toggle so status filtering is meaningful.
    for i, t in enumerate(st.session_state.tasks):
        c_done, c_desc = st.columns([1, 6])
        with c_done:
            t["completed"] = st.checkbox("Done", value=t.get("completed", False), key=f"done_{i}")
        with c_desc:
            extras = []
            if t.get("fixed_time"):
                extras.append(f"@ {t['fixed_time']}")
            if t.get("interval_hours"):
                extras.append(f"every {t['interval_hours']:g}h")
            suffix = f" ({', '.join(extras)})" if extras else ""
            st.write(
                f"**{t['title']}** — {t['duration_minutes']} min · {t['priority']} · "
                f"{t['category']} · {t.get('pet', '?')}{suffix}"
            )
    if st.button("Clear tasks"):
        st.session_state.tasks = []
else:
    st.info("No tasks yet. Add one above.")

st.divider()

# --- Build schedule ------------------------------------------------------------

st.subheader("Build Schedule")

# Filter which tasks feed the scheduler, by pet and by completion status.
filter_pets = [p.name for p in owner.pets] or [pet_name]
col_fp, col_fc = st.columns(2)
with col_fp:
    include_pets = st.multiselect("Schedule for", filter_pets, default=filter_pets)
with col_fc:
    include_completed = st.checkbox("Include completed tasks", value=False)

if st.button("Generate schedule", type="primary"):
    selected = [
        t
        for t in st.session_state.tasks
        if t.get("pet", filter_pets[0]) in include_pets
        and (include_completed or not t.get("completed", False))
    ]
    if not selected:
        st.warning("No tasks match the current pet/status filters.")
    else:
        blackout_times = [w.strip() for w in blackout_raw.split(",") if w.strip()]
        prefs = OwnerPreferences(
            available_minutes=int(available_minutes),
            preferred_start_time=preferred_start.strip() or "08:00",
            blackout_times=blackout_times,
            group_by_category=group_by_category,
        )

        owner = st.session_state.owner
        owner.preferences = prefs
        if not owner.pets:  # fall back to the current input if no pet was added
            owner.add_pet(Pet(pet_name, Species(species)))

        tasks = [
            Task(
                title=t["title"],
                duration_minutes=t["duration_minutes"],
                priority=Priority(t["priority"]),
                category=Category(t["category"]),
                recurring=bool(t.get("interval_hours")),
                interval_hours=float(t.get("interval_hours", 0.0)),
                fixed_time=t.get("fixed_time", ""),
                completed=bool(t.get("completed", False)),
                pet_name=t.get("pet", ""),
            )
            for t in selected
        ]

        scheduler = Scheduler(prefs)

        # Heads-up FIRST: two tasks booked at the exact same clock time is
        # something only the owner can resolve (move one, or accept it), so it
        # is surfaced up top — before the plan — with the pets named.
        double_booked = scheduler.detect_time_conflicts(tasks)
        for note in double_booked:
            st.warning(f"⚠️ Double-booked — {note} Consider moving one.")

        try:
            plan = scheduler.build_plan(tasks, date.today())
        except ValueError:
            st.error("Check your time formats — start and blackout windows must be HH:MM.")
        else:
            st.success(
                f"Plan for {', '.join(include_pets)}: {len(plan.scheduled)} task(s) "
                f"scheduled, {plan.total_minutes} min total."
            )

            # Chronological appointment list (fixed-time tasks only), via
            # Scheduler.sort_by_time — a quick "what's on the clock today" view.
            timed = [t for t in scheduler.sort_by_time(tasks) if t.fixed_time]
            if timed:
                st.markdown("**⏰ Appointments (chronological)**")
                st.table(
                    [
                        {
                            "Time": t.fixed_time,
                            "Task": t.title,
                            "Pet": t.pet_name or "—",
                            "Duration (min)": t.duration_minutes,
                        }
                        for t in timed
                    ]
                )

            st.markdown("**🗓️ Today's plan**")
            if plan.scheduled:
                st.table(plan.to_table())
            else:
                st.info("Nothing could be placed in the available time.")

            if plan.skipped:
                st.warning(
                    "Skipped (no time left): "
                    + ", ".join(t.title for t in plan.skipped)
                )
            if plan.conflicts:
                # These are adjustments the planner already made (pushed a task
                # past a blackout or a fixed time it couldn't honor) — shown so
                # the owner knows what changed, distinct from the double-booking
                # heads-up above.
                st.warning(
                    "The planner adjusted these to make everything fit:\n"
                    + "\n".join(f"- {c}" for c in plan.conflicts)
                )

            with st.expander("Why this plan?", expanded=True):
                st.text(plan.explain())
