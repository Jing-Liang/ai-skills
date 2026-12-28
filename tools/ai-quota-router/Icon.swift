import AppKit
let img=NSImage(size:NSSize(width:1024,height:1024))
img.lockFocus()
let box=NSBezierPath(roundedRect:NSRect(x:82,y:82,width:860,height:860),xRadius:193,yRadius:193)
NSGradient(starting:NSColor(srgbRed:0.13,green:0.21,blue:0.34,alpha:1),ending:NSColor(srgbRed:0.035,green:0.055,blue:0.14,alpha:1))!.draw(in:box,angle:-90)
for (i,c) in [NSColor.systemMint,NSColor.systemIndigo,NSColor.systemOrange].enumerated(){
 let r=CGFloat(323-93*i)
 for back in [true,false]{
 let path=NSBezierPath()
 path.appendArc(withCenter:NSPoint(x:512,y:512),radius:r,startAngle:90,endAngle:back ? -269 : CGFloat([-211,-139,-57][i]),clockwise:true)
 path.lineWidth=71;path.lineCapStyle = .round
 (back ? c.withAlphaComponent(0.16):c).setStroke();path.stroke()
 }
}
img.unlockFocus()
let rep=NSBitmapImageRep(data:img.tiffRepresentation!)!
try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"work/rings.png"))
