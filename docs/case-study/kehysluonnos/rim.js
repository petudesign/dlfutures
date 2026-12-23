/** The window's rim, like the dial over an elevator door. For web/map.js, in place of the arc drawn after restore(). */
function drawRim(context, { x, y, radius }, { mapBrass: brass, background }) {
  const ring = (at, width, color) => {
    context.beginPath();
    context.arc(x, y, at, 0, 2 * Math.PI);
    context.lineWidth = width;
    context.strokeStyle = color;
    context.stroke();
  };
  context.save();
  context.globalAlpha = 1;
  context.lineCap = "butt";
  context.lineJoin = "miter";
  ring(radius - 5, 10, background);
  ring(radius - 1.5, 3, brass);
  ring(radius - 9.5, 1, brass);
  context.translate(x, y);
  context.fillStyle = background;
  for (let mark = 0; mark < 48; mark++) {
    context.beginPath();
    if (mark % 12) {
      context.moveTo(0, 3 - radius);
      context.lineTo(0, 7 - radius);
    } else {
      // A key at each quarter, with the same steps as the doors.
      for (const [side, down] of [[-16, 2], [-16, 6], [-10, 6], [-10, 10], [-5, 10], [-5, 14], [5, 14], [5, 10], [10, 10], [10, 6], [16, 6], [16, 2]]) context.lineTo(side, down - radius);
      context.fill();
    }
    context.lineWidth = 1.5;
    context.strokeStyle = brass;
    context.stroke();
    context.rotate(Math.PI / 24);
  }
  context.restore();
}
