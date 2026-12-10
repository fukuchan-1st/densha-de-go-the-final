// Keep the instrument art at its authored scale. Only move the dashboard
// vertically so the driving view above it stays open.
export function beginCabDashboard(ctx,sourceTop,targetFraction=.57){
 const {width,height}=ctx.canvas;
 const top=Math.max(sourceTop,height*targetFraction);
 ctx.save();
 ctx.beginPath();
 ctx.rect(0,top,width,height-top);
 ctx.clip();
 ctx.translate(0,top-sourceTop);
}
