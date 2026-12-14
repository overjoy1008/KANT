const assert=require('node:assert/strict');const g=require('../web/geometry.js');
assert(g.cameraRay(0,0)>0,'Left screen must sample ROS-positive-y (left), not right');
assert(g.cameraRay(0,1)<0,'Right screen must sample ROS-negative-y (right)');
assert(g.cameraRay(.4,.5)>.39,'A/positive yaw must turn camera left');
assert(g.screenYaw(.4)<0,'Map arrow must rotate counterclockwise on the screen');
const p=g.gridPoint(1,3,[1,2,Math.PI/2],.5);assert(Math.abs(p[0]-2)<1e-8);assert(Math.abs(p[1])<1e-8);
console.log('Camera/ROS/minimap handedness regression checks passed.');
