    // Slide-Over Drawer Inspection Logic
    const sidebar = document.getElementById("sidebar");
    let currentSelectedEntity = null;
    let detailsOpener = null;

    // The panel takes the keyboard when it opens, and gives it back when it closes.
    function openDetails() {
      if (!sidebar.classList.contains("active")) detailsOpener = document.activeElement;
      sidebar.classList.add("active");
      document.getElementById("side-close").focus();
    }

    function closeDetails() {
      if (!sidebar.classList.contains("active")) return;
      sidebar.classList.remove("active");
      detailsOpener?.focus?.();
    }

    window.inspectEntity = function(nid) {
      const n = nodeMap.get(nid);
      if (!n) return;
      currentSelectedEntity = n;
      openDetails();

      document.getElementById("side-badge").textContent = n.type;
      document.getElementById("side-domain").textContent = n.domain;
      document.getElementById("side-name").textContent = n.name;
      const lineStr = n.start_line ? `:L${n.start_line}` : '';
      document.getElementById("side-path").textContent = `${n.path}${lineStr}`;

      const docGroup = document.getElementById("group-doc");
      if (n.docstring) {
        docGroup.style.display = "block";
        document.getElementById("side-doc").textContent = n.docstring;
      } else {
        docGroup.style.display = "none";
      }

      document.getElementById("group-subsystem-items").style.display = "none";

      const inList = inEdges.get(n.id) || [];
      document.getElementById("side-in-count").textContent = inList.length;
      document.getElementById("side-in-list").innerHTML = inList.map(e => `
        <div class="conn-item" role="button" tabindex="0" onclick="inspectEntity(${jsArg(e.source.id)})">
          <span class="symbol">${escapeHtml(e.source.name)}</span>
          <span class="runs-meta">${escapeHtml(e.type)}</span>
        </div>
      `).join('') || '<p class="conn-empty">Nothing uses this</p>';

      const outList = outEdges.get(n.id) || [];
      document.getElementById("side-out-count").textContent = outList.length;
      document.getElementById("side-out-list").innerHTML = outList.map(e => `
        <div class="conn-item" role="button" tabindex="0" onclick="inspectEntity(${jsArg(e.target.id)})">
          <span class="symbol">${escapeHtml(e.target.name)}</span>
          <span class="runs-meta">${escapeHtml(e.type)}</span>
        </div>
      `).join('') || '<p class="conn-empty">Uses nothing else</p>';
    };

    window.inspectSubsystem = function(domName) {
      const sub = subsystemsData[domName];
      if (!sub) return;
      currentSelectedEntity = {
        name: sub.name,
        type: "Subsystem",
        domain: sub.tier,
        path: `agtoosa/${sub.name.toLowerCase().split(' ')[0]}`,
        docstring: sub.desc,
        id: `domain:${sub.name}`
      };

      openDetails();
      document.getElementById("side-badge").textContent = "Part";
      document.getElementById("side-domain").textContent = sub.tier;
      document.getElementById("side-name").textContent = sub.name;
      document.getElementById("side-path").textContent = `${sub.total_entities} items in ${sub.files_count} files`;

      document.getElementById("group-doc").style.display = "block";
      document.getElementById("side-doc").textContent = sub.desc;

      // Render contained symbols
      const membersGroup = document.getElementById("group-subsystem-items");
      membersGroup.style.display = "block";
      const nodesInDom = domainNodes.get(domName) || [];
      document.getElementById("subsystem-items-count").textContent = nodesInDom.length;
      document.getElementById("subsystem-members-container").innerHTML = nodesInDom.slice(0, 40).map(n => `
        <div class="conn-item" role="button" tabindex="0" onclick="inspectEntity(${jsArg(n.id)})">
          <span class="symbol">${escapeHtml(n.name)}</span>
          <span class="runs-meta">${escapeHtml(n.type)}</span>
        </div>
      `).join('');

      // Cross domain connections
      const inConduits = conduitData.filter(c => c.target === domName);
      document.getElementById("side-in-count").textContent = inConduits.length;
      document.getElementById("side-in-list").innerHTML = inConduits.map(c => `
        <div class="conn-item" role="button" tabindex="0" onclick="inspectSubsystem(${jsArg(c.source)})">
          <span class="symbol">${escapeHtml(c.source)}</span>
          <span class="runs-meta">${c.count} calls</span>
        </div>
      `).join('') || '<p class="conn-empty">No other part uses this</p>';

      const outConduits = conduitData.filter(c => c.source === domName);
      document.getElementById("side-out-count").textContent = outConduits.length;
      document.getElementById("side-out-list").innerHTML = outConduits.map(c => `
        <div class="conn-item" role="button" tabindex="0" onclick="inspectSubsystem(${jsArg(c.target)})">
          <span class="symbol">${escapeHtml(c.target)}</span>
          <span class="runs-meta">${c.count} calls</span>
        </div>
      `).join('') || '<p class="conn-empty">Uses no other part</p>';
    };

    document.getElementById("side-close").addEventListener("click", closeDetails);

    // AI Context Pack Exporter
    function showToast(msg) {
      const toast = document.getElementById("toast");
      if (!toast) return;
      toast.textContent = msg;
      toast.classList.add("show");
      setTimeout(() => toast.classList.remove("show"), 2800);
    }
    window.showToast = showToast;

    window.copyAiContext = function(targetId) {
      const n = nodeMap.get(targetId) || currentSelectedEntity;
      if (!n) return;

      const inList = inEdges.get(n.id) || [];
      const outList = outEdges.get(n.id) || [];

      const q = String.fromCharCode(96);
      let pack = "# Agtoosa Bounded Context Pack: " + n.name + " (" + n.type + ")\n\n";
      pack += "- **File Location**: " + q + n.path + (n.start_line ? ':L' + n.start_line : '') + q + "\n";
      pack += "- **Subsystem**: " + n.domain + "\n";
      if (n.docstring) {
        pack += "- **Architectural Intent**: " + n.docstring + "\n";
      }
      pack += "\n## Ingress (Incoming Callers - " + inList.length + ")\n";
      inList.slice(0, 10).forEach(e => {
        pack += "- " + q + e.source.name + q + " (" + e.source.type + " in " + q + e.source.path + q + ") via " + q + e.type + q + "\n";
      });
      pack += "\n## Egress (Outgoing Dependencies - " + outList.length + ")\n";
      outList.slice(0, 10).forEach(e => {
        pack += "- " + q + e.target.name + q + " (" + e.target.type + " in " + q + e.target.path + q + ") via " + q + e.type + q + "\n";
      });

      navigator.clipboard.writeText(pack).then(() => {
        showToast(`Copied a summary of ${n.name} for your coding agent.`);
      });
    };

    document.getElementById("btn-copy-ai").addEventListener("click", () => {
      if (currentSelectedEntity) copyAiContext(currentSelectedEntity.id);
    });

    document.getElementById("btn-open-blast").addEventListener("click", () => {
      if (currentSelectedEntity) {
        closeDetails();
        switchView("blast");
        selectBlastNode(currentSelectedEntity.id);
      }
    });

    document.getElementById("btn-copy-path").addEventListener("click", () => {
      if (currentSelectedEntity?.path) {
        navigator.clipboard.writeText(currentSelectedEntity.path);
        showToast(`Copied: ${currentSelectedEntity.path}`);
      }
    });

