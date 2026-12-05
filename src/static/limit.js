// shows the 10 hour pop up before a job is saved or moved (FR-12, FR-13)
var forms = document.querySelectorAll(".limit-form");
var box = document.getElementById("popup");
var waiting = null; // the form that is waiting for Kelly's answer
var i = 0;

while (i < forms.length) {
  forms[i].addEventListener("submit", function (e) {
    e.preventDefault(); // stop the save until we know about the hours
    var f = this;
    var house = f.dataset.house || f.elements["house_id"].value; // move form already knows the house
    var day = f.elements["job_date"].value;
    var skip = f.dataset.job || 0; // the job being moved does not count against itself
    fetch("/jobs/check?house_id=" + house + "&job_date=" + day + "&skip=" + skip)
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.over) {
          waiting = f;
          box.style.display = "block"; // show the pop up
        } else {
          f.submit();
        }
      });
  });
  i++;
}

document.getElementById("continue").onclick = function () {
  waiting.elements["confirmed"].value = "1"; // Kelly said keep going
  waiting.submit();
};

document.getElementById("no").onclick = function () {
  history.back(); // goes back to the last page and nothing is saved
};
