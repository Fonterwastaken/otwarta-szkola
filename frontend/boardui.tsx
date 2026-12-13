import React from "react";
import {createRoot} from "react-dom/client";
import {I18nProvider} from "react-aria-components";
import {Select, SelectItem} from "@/components/base/select/select";
import {Button} from "@/components/base/buttons/button";
import {Chip} from "@/components/base/badges/chip";
import {Counter} from "@/components/base/badges/counter";

const mounted = new Map<HTMLElement, ReturnType<typeof createRoot>>();
let observer: MutationObserver | undefined;
function observeUnmounts(){
  if(observer) return;
  observer = new MutationObserver(()=>{
    for(const [host, root] of mounted){
      if(!host.isConnected){mounted.delete(host);root.unmount();}
    }
  });
  observer.observe(document.body,{childList:true,subtree:true});
}
// The original native select remains the one value/event contract with Skedio.
// React Aria exclusively owns the visible trigger, open state, options and focus.
function mountRole(native: HTMLSelectElement, wrapper: HTMLElement, closeLegacy: ()=>void){
  const host = document.createElement("div");
  host.dataset.boarduiReactRoot="Select";
  host.className="bui-role-host";
  wrapper.append(host);
  const root=createRoot(host);
  mounted.set(host,root);
  observeUnmounts();
  host.addEventListener("pointerdown",closeLegacy,{capture:true});
  const draw=()=>{
    if(!host.isConnected)return;
    const items=[...native.options].map(o=>({id:o.value,label:o.textContent||o.value,disabled:o.disabled}));
    const selected=items.find(o=>o.id===native.value);
    root.render(<I18nProvider locale="pl-PL"><Select
      aria-label="Konto demonstracyjne"
      className="bui-role-select w-full"
      triggerClassName="sk-trigger bui-role-trigger"
      popoverClassName="bui-role-popover"
      selectedKey={native.value}
      isDisabled={native.disabled}
      disabledKeys={items.filter(o=>o.disabled).map(o=>o.id)}
      onSelectionChange={key=>{
        if(key==null||String(key)===native.value)return;
        if(!items.some(o=>o.id===String(key)&&!o.disabled))return;
        native.value=String(key);
        native.dispatchEvent(new Event("input",{bubbles:true}));
        if(native.isConnected)native.dispatchEvent(new Event("change",{bubbles:true}));
      }}
      renderValue={<span className="bui-role-value">{selected?.label.split(" · ")[0]||"Wybierz konto"}</span>}
    >{items.map(item=><SelectItem key={item.id} id={item.id} textValue={item.label}>{item.label}</SelectItem>)}</Select></I18nProvider>);
  };
  native.addEventListener("change",draw);
  native.addEventListener("input",draw);
  (native as HTMLSelectElement & {_skSync?:()=>void})._skSync=draw;
  draw();
}
// Export the genuine upstream components for staged migration; existing native workflow
// components remain owned by app.js, never by two renderers at the same time.
(globalThis as any).SkedioBoardUIReact={mountRole,Button,Chip,Counter,source:"c87984b6bb7cb691a1cd560e9ae2a75a7ffb6c89"};
