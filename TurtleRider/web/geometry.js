/* ROS is x-forward, y-left, positive yaw counterclockwise. Screen x grows right. */
(function(root){const geometry={
 cameraRay(yaw,u,fov=1.22){return yaw+(.5-u)*fov;},
 screenYaw(yaw,originYaw=0){return originYaw-yaw;},
 gridPoint(x,y,origin,resolution){const dx=x-origin[0],dy=y-origin[1],c=Math.cos(origin[2]),s=Math.sin(origin[2]);return [(c*dx+s*dy)/resolution,(-s*dx+c*dy)/resolution];}
};if(typeof module!=='undefined')module.exports=geometry;else root.RiderGeometry=geometry;})(globalThis);
