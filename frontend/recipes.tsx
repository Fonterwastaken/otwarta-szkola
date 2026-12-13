import React from "react";
import {renderToStaticMarkup} from "react-dom/server";
import {writeFileSync,mkdirSync} from "node:fs";
import {Button} from "@/components/base/buttons/button";
import {Chip} from "@/components/base/badges/chip";
import {Counter} from "@/components/base/badges/counter";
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
mkdirSync("web",{recursive:true});
writeFileSync("web/boardui-recipes.js","/* Rendered with the original BoardUI React components at build time. */\nglobalThis.SkedioBoardUIRecipes="+JSON.stringify({buttons,chips,counters})+";\n");
