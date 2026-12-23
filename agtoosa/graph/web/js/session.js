    // Studio session token: it arrives in the URL fragment of the link Studio printed,
    // which the browser never sends to the server, and goes back only as a request header.
    const STUDIO_TOKEN_KEY = "agtoosa_studio_token";
    const STUDIO_TOKEN_NOTICE = "Changes need the link Studio printed when it started.";

    function takeStudioToken() {
      const match = /^#token=([A-Za-z0-9_-]+)$/.exec(window.location.hash);
      if (!match) return false;
      sessionStorage.setItem(STUDIO_TOKEN_KEY, match[1]);
      // Drop it from the address bar so it is not shared by accident.
      history.replaceState(null, "", window.location.pathname + window.location.search);
      return true;
    }

    // Every request that changes something or reads run data goes through here.
    function studioFetch(url, options = {}) {
      const headers = { ...(options.headers || {}) };
      const token = sessionStorage.getItem(STUDIO_TOKEN_KEY);
      if (token) headers["X-Agtoosa-Token"] = token;
      return fetch(url, { ...options, headers });
    }

    async function checkStudioSession() {
      // A saved graph_view.html has no server, so there is nothing to authorise.
      if (!window.location.protocol.startsWith("http")) return;
      try {
        const res = await studioFetch("/api/studio/session");
        if (!res.ok) return;
        const session = await res.json();
        const notice = document.getElementById("studio-session-notice");
        if (!notice) return;
        notice.textContent = "🔒 You can browse the graph. " + STUDIO_TOKEN_NOTICE;
        notice.hidden = session.read_only || session.authorized;
      } catch (err) {
        console.debug("Studio session check failed", err);
      }
    }

    takeStudioToken();
    window.addEventListener("hashchange", () => { if (takeStudioToken()) checkStudioSession(); });
    checkStudioSession();
