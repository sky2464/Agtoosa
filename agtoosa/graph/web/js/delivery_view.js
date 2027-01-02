    // Delivery: every story with its tasks and how many criteria a test names, newest first.
    const deliveryContainer = document.getElementById("delivery-container");
    const storyNumber = s => parseInt((String(s.name).match(/\d+/) || [0])[0], 10);
    [...storyData].sort((a, b) => storyNumber(b) - storyNumber(a)).forEach(s => {
      const card = document.createElement("div");
      card.className = "story-card";
      card.innerHTML = `
        <div class="story-card-left">
          <h2 class="studio-list-title">${escapeHtml(s.name)}</h2>
          <p class="runs-meta">${escapeHtml(s.path)}</p>
        </div>
        <div class="story-card-right">
          <span>${s.tasks_count} ${s.tasks_count === 1 ? "task" : "tasks"}</span>
          <span>${s.criteria_count ? `${s.criteria_tested} of ${s.criteria_count} criteria have a test` : "No criteria yet"}</span>
        </div>
      `;
      deliveryContainer.appendChild(card);
    });
