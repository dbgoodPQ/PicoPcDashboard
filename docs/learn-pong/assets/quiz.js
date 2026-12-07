/* Reusable multiple-choice quiz with instant feedback.
 *
 * Usage in a lesson:
 *   <div id="quiz1" class="quiz"></div>
 *   <script src="../assets/quiz.js"></script>
 *   <script>
 *     Quiz.mount(document.getElementById("quiz1"), [
 *       { q: "Question?", options: ["a", "b", "c", "d"], answer: 2,
 *         why: "Explanation shown after answering." },
 *     ]);
 *   </script>
 *
 * Rules for authors: options of one question have the same number of words
 * (and close to the same length); vary the position of the right answer.
 */
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.innerHTML = text;
    return e;
  }

  function mount(root, questions) {
    let answered = 0, right = 0;
    root.innerHTML = "";
    const score = el("div", "score");
    const reset = el("button", "reset", "↺ Try again");
    reset.onclick = () => mount(root, questions);

    questions.forEach((item, qi) => {
      const box = el("div", "q");
      box.appendChild(el("div", "q-text", (qi + 1) + ". " + item.q));
      const opts = el("div", "opts");
      const buttons = item.options.map((text, oi) => {
        const b = el("button", "opt", String.fromCharCode(65 + oi) + ". " + text);
        b.onclick = () => {
          buttons.forEach(x => (x.disabled = true));
          buttons[item.answer].classList.add("right");
          if (oi === item.answer) right++;
          else b.classList.add("wrong");
          box.classList.add("done");
          answered++;
          if (answered === questions.length) {
            score.textContent = "Score: " + right + " / " + questions.length +
              (right === questions.length ? ": all correct." :
               ": reread the sections behind the ones you missed, then try again tomorrow.");
          }
        };
        opts.appendChild(b);
        return b;
      });
      box.appendChild(opts);
      box.appendChild(el("div", "why", item.why));
      root.appendChild(box);
    });
    root.appendChild(score);
    root.appendChild(reset);
  }

  window.Quiz = { mount };
})();
