import React from "react";
import {renderToStaticMarkup} from "react-dom/server";
import {writeFileSync,mkdirSync} from "node:fs";
import {Button} from "@/components/base/buttons/button";
import {Chip} from "@/components/base/badges/chip";
import {Counter} from "@/components/base/badges/counter";
import {Input, inputFieldClassName} from "@/components/base/input/input";
import {Textarea} from "@/components/base/textarea/textarea";
const buttons:Record<string,string>={};
for(const variant of ["primary","secondary","ghost","danger"] as const){
 for(const size of ["medium","small","xs"] as const){
  buttons[variant+":"+size]=renderToStaticMarkup(<Button variant={variant} size={size} className="__SK_CLASS__" data-action="__SK_ACTION__" data-sk-attrs="__SK_ATTRS__" data-boardui-rendered="Button">__SK_LABEL__</Button>);
 }
}
const chips:Record<string,string>={};
for(const color of ["lime","rose","yellow","blue","gray","soft"] as const){
 chips[color]=renderToStaticMarkup(<Chip color={color} variant="caption" className="__SK_CLASS__" data-boardui-rendered="Chip">__SK_LABEL__</Chip>);
}
const counters:Record<string,string>={};
for(const color of ["primary","neutral"] as const){
 counters[color]=renderToStaticMarkup(<Counter color={color} className="__SK_CLASS__" data-boardui-rendered="Counter">__SK_LABEL__</Counter>);
}
// Extract the original editable-node classes from composed upstream components.
// Do not copy their generated IDs/labels or create duplicate successful controls.
const classOf=(html:string,tag:string)=>{
 const node=html.match(new RegExp("<"+tag+"(?:\\s[^>]*|)>"))?.[0];
 const value=node?.match(/class="([^"]+)"/)?.[1];
 if(!value)throw new Error("Missing BoardUI "+tag+" recipe");
 return value;
};
const fields={
 input:classOf(renderToStaticMarkup(<Input aria-label="Pole" />),"input"),
 textarea:classOf(renderToStaticMarkup(<Textarea aria-label="Pole" />),"textarea"),
 shell:inputFieldClassName({isFocusWithin:false,isHovered:false,isDisabled:false,isInvalid:false})
};
mkdirSync("web",{recursive:true});
writeFileSync("web/boardui-recipes.js","/* Rendered with the original BoardUI React components at build time. */\nglobalThis.SkedioBoardUIRecipes="+JSON.stringify({buttons,chips,counters,fields})+";\n");
