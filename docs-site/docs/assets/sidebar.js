// Collapse or expand the left navigation on wide screens, remembering the choice.
const KEY = "xharness-eval.sidebar";
const root = document.documentElement;
const remembered = () => {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
};
const remember = (state) => {
  try {
    localStorage.setItem(KEY, state);
  } catch {
    // Storage can be blocked; the toggle still works for this page.
  }
};

function apply(state, button) {
  root.dataset.sidebar = state;
  button.setAttribute("aria-expanded", String(state !== "collapsed"));
  button.title = state === "collapsed" ? "Show navigation" : "Hide navigation";
  button.setAttribute("aria-label", button.title);
}

const header = document.querySelector(".md-header__inner");

if (header) {
  const button = document.createElement("button");

  button.type = "button";
  button.className = "sidebar-toggle";
  button.setAttribute("aria-controls", "site-navigation");
  button.innerHTML =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h18v16H3zm2 2v12h4V6zm6 0v12h8V6z"/></svg>';
  document.querySelector(".md-sidebar--primary")?.setAttribute("id", "site-navigation");
  header.querySelector(".md-header__title")?.before(button);
  apply(remembered() === "collapsed" ? "collapsed" : "expanded", button);
  button.addEventListener("click", () => {
    const next = root.dataset.sidebar === "collapsed" ? "expanded" : "collapsed";

    apply(next, button);
    remember(next);
  });
}
