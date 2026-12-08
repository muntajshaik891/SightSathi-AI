/**
 * SightSathi AI - Global UI Interactions
 * Handles dark mode persistence, mobile navigation, and scroll-reveal animations.
 */

(function () {
  const THEME_KEY = "sightsathi-theme";
  const root = document.documentElement;
  const themeBtn = document.getElementById("themeToggle");

  function applyTheme(theme) {
    if (theme === "dark") {
      root.setAttribute("data-theme", "dark");
      if (themeBtn) {
        themeBtn.textContent = "☀️";
        themeBtn.setAttribute("aria-label", "Switch to light mode");
      }
    } else {
      root.removeAttribute("data-theme");
      if (themeBtn) {
        themeBtn.textContent = "🌙";
        themeBtn.setAttribute("aria-label", "Switch to dark mode");
      }
    }
  }

  // Initialize saved theme or system preference
  const savedTheme = localStorage.getItem(THEME_KEY);
  if (savedTheme === "dark" || savedTheme === "light") {
    applyTheme(savedTheme);
  } else {
    applyTheme("light");
  }

  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      localStorage.setItem(THEME_KEY, next);
      applyTheme(next);
      window.dispatchEvent(new CustomEvent("sightsathi-theme-change", { detail: next }));
    });
  }

  // Mobile Hamburger Menu
  const hamburger = document.getElementById("hamburgerBtn");
  const navLinks = document.getElementById("navLinks");
  if (hamburger && navLinks) {
    hamburger.addEventListener("click", () => {
      const isOpen = navLinks.classList.toggle("open");
      hamburger.setAttribute("aria-expanded", String(isOpen));
    });
  }

  // Scroll-reveal animations
  const revealEls = document.querySelectorAll(".reveal");
  if (revealEls.length > 0) {
    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.1 }
      );
      revealEls.forEach((el) => observer.observe(el));
    } else {
      revealEls.forEach((el) => el.classList.add("is-visible"));
    }
  }
})();

/**
 * Helper for Chart.js theme-aware colors.
 */
window.getChartTheme = function () {
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  return {
    textColor: isDark ? "#cbd5e1" : "#334155",
    gridColor: isDark ? "rgba(148, 163, 184, 0.16)" : "rgba(15, 23, 42, 0.08)",
  };
};
