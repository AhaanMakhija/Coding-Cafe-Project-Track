// ORBIT calendar: draws FullCalendar and wires up the layer toggles.
// The data comes from three JSON routes, whose URLs are read from data-* attributes
// on #calendar so this file never hard-codes a URL.

document.addEventListener("DOMContentLoaded", () => {
  const el = document.getElementById("calendar");
  if (!el || !window.FullCalendar) return;

  // One event source per layer. FullCalendar calls each URL with ?start=&end=
  // for the dates on screen and draws whatever JSON comes back. A page only
  // gets the layers it gives a URL for: the course page has no campus layer.
  const layers = [
    ["campus",  el.dataset.eventsUrl,       "#1f5a63"],
    ["course",  el.dataset.courseEventsUrl, "#6b4f9e"],
    ["classes", el.dataset.classesUrl,      "#e2552d"],
  ];
  const sources = {};
  for (const [id, url, color] of layers) {
    if (url) sources[id] = { id, url, color, textColor: "#fbf8f2" };
  }

  // Phones (same 760px as the phone layout in orbit.css) can't fit seven columns:
  // they get a 3-day grid instead of the week, and a month of coloured dots
  // (the "cal-narrow" class in orbit.css). Tablets and computers get the full week.
  const isNarrow = () => window.innerWidth < 760;
  const gridView = () => (isNarrow() ? "timeGridThreeDay" : "timeGridWeek");
  const toolbarFor = () => ({
    left: "prev,next today",
    center: "title",
    right: `dayGridMonth,${gridView()},listWeek`,
  });

  const calendar = new FullCalendar.Calendar(el, {
    initialView: isNarrow() ? "listWeek" : "timeGridWeek",
    firstDay: 1,                 // weeks start on Monday
    nowIndicator: true,
    height: "auto",
    slotMinTime: "07:00:00",
    slotMaxTime: "24:00:00",     // late deadlines (e.g. 11 PM) must still show
    allDaySlot: false,
    views: {
      timeGridThreeDay: { type: "timeGrid", duration: { days: 3 }, buttonText: "3 days" },
    },
    // 12-hour times with AM/PM everywhere, matching the rest of ORBIT ("2:30 PM").
    // meridiem must be set, or FullCalendar shortens "2:30 PM" to "2:30p" or drops it.
    // omitZeroMinute turns "10:00 AM" into "10 AM", which fits in small blocks.
    eventTimeFormat: { hour: "numeric", minute: "2-digit", omitZeroMinute: true, meridiem: "short", hour12: true },
    slotLabelFormat: { hour: "numeric", omitZeroMinute: true, meridiem: "short", hour12: true },
    headerToolbar: toolbarFor(),
    buttonText: { today: "Today", month: "Month", week: "Week", list: "List" },
    // The day numbers (and, on phones, whole days in Month) open that day's list.
    navLinks: true,
    navLinkDayClick: (date) => calendar.changeView("listDay", date),
    dateClick: ({ date, view }) => {
      if (isNarrow() && view.type === "dayGridMonth") calendar.changeView("listDay", date);
    },
    eventSources: Object.values(sources),
    datesSet: ({ view }) => showEndTimes(view),
    // Turning a phone or tablet (or resizing a window) swaps in the grid that fits.
    windowResize: ({ view }) => {
      fitToScreen();
      showEndTimes(view);
      if (view.type === "timeGridWeek" || view.type === "timeGridThreeDay") {
        calendar.changeView(gridView());
      }
    },
  });

  function fitToScreen() {
    el.classList.toggle("cal-narrow", isNarrow());
    calendar.setOption("headerToolbar", toolbarFor());
  }

  // A small block on a phone's time grid only has room for its start time ("9 AM");
  // everywhere else, including lists, shows "9 AM – 10:30 AM".
  function showEndTimes(view) {
    const wanted = !(isNarrow() && view.type.startsWith("timeGrid"));
    if (calendar.getOption("displayEventEnd") !== wanted) calendar.setOption("displayEventEnd", wanted);
  }

  fitToScreen();
  calendar.render();

  // Layer toggles: add or remove that layer's event source.
  document.querySelectorAll("input[data-layer]").forEach((box) => {
    // Browsers remember ticks after Back or a reload, so a box can start unticked:
    // hide that layer straight away so the boxes and the calendar agree.
    if (!box.checked) calendar.getEventSourceById(box.dataset.layer)?.remove();
    box.addEventListener("change", () => {
      const layer = box.dataset.layer;
      const current = calendar.getEventSourceById(layer);
      if (box.checked && !current) calendar.addEventSource(sources[layer]);
      if (!box.checked && current) current.remove();
    });
  });
});
