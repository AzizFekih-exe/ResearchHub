try {
        const t = localStorage.getItem("rh-theme") || "system";
        document.documentElement.dataset.theme =
          t === "dark" ||
          (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches)
            ? "dark"
            : "light";
      } catch {}
