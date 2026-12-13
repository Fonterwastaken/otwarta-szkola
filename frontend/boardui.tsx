import React from "react";
import {createRoot} from "react-dom/client";
import {I18nProvider} from "react-aria-components";
import {Select, SelectItem} from "@/components/base/select/select";
import {Button} from "@/components/base/buttons/button";
import {Chip} from "@/components/base/badges/chip";
import {Counter} from "@/components/base/badges/counter";
import {SegmentedControl, SegmentedControlItem} from "@/components/base/segmented-control/segmented-control";

const mounted = new Map<HTMLElement, {root: ReturnType<typeof createRoot>; cleanup: ()=>void}>();
let observer: MutationObserver | undefined;
function observeUnmounts(){
  if(observer) return;
  observer = new MutationObserver(()=>{
    for(const [host, entry] of mounted){
      if(!host.isConnected){mounted.delete(host);entry.cleanup();entry.root.unmount();}
    }
  });
  observer.observe(document.body,{childList:true,subtree:true});
}
// The original native select remains the one value/event contract with Skedio.
// React Aria exclusively owns the visible trigger, open state, options and focus.
function mountSelect(native: HTMLSelectElement, wrapper: HTMLElement, closeLegacy: ()=>void, role=false){
  const host = document.createElement("div");
  host.dataset.boarduiReactRoot="Select";
  host.className=role?"bui-role-host":"bui-field-host";
  wrapper.append(host);
  const root=createRoot(host);
  observeUnmounts();
  host.addEventListener("pointerdown",closeLegacy,{capture:true});
  host.addEventListener("keydown",event=>{if(["Enter"," ","ArrowDown"].includes(event.key))closeLegacy();},{capture:true});
  // Prefix keys so an empty native filter value is a real selectable option.
  const keyFor=(value:string)=>"native:"+value;
  const draw=()=>{
    if(!host.isConnected)return;
    const items=[...native.options].map(o=>({id:keyFor(o.value),value:o.value,label:o.textContent||o.value,disabled:o.disabled}));
    const selected=items.find(o=>o.value===native.value);
    root.render(<I18nProvider locale="pl-PL"><Select
      aria-label={role?"Konto demonstracyjne":native.getAttribute("aria-label")||"Wybierz"}
      className={role?"bui-role-select w-full":"bui-field-select w-full"}
      triggerClassName={role?"sk-trigger bui-role-trigger":"sk-trigger bui-field-trigger"}
      popoverClassName={role?"bui-role-popover":"bui-field-popover"}
      selectedKey={selected?.id??null}
      isDisabled={native.disabled}
      disabledKeys={items.filter(o=>o.disabled).map(o=>o.id)}
      onSelectionChange={key=>{
        const item=items.find(o=>o.id===String(key)&&!o.disabled);
        if(!item||item.value===native.value)return;
        native.value=item.value;
        native.dispatchEvent(new Event("input",{bubbles:true}));
        if(native.isConnected)native.dispatchEvent(new Event("change",{bubbles:true}));
      }}
      renderValue={<span className={role?"bui-role-value":"bui-field-value"}>{(role?selected?.label.split(" · ")[0]:selected?.label)||(role?"Wybierz konto":"Wybierz")}</span>}
    >{items.map(item=><SelectItem key={item.id} id={item.id} textValue={item.label}>{item.label}</SelectItem>)}</Select></I18nProvider>);
  };
  native.addEventListener("change",draw);
  native.addEventListener("input",draw);
  (native as HTMLSelectElement & {_skSync?:()=>void})._skSync=draw;
  const changes=new MutationObserver(draw);
  changes.observe(native,{attributes:true,childList:true,subtree:true,characterData:true,attributeFilter:["disabled","selected","label","value","aria-label"]});
  mounted.set(host,{root,cleanup:()=>{changes.disconnect();native.removeEventListener("change",draw);native.removeEventListener("input",draw);}});
  draw();
}
function mountRole(native:HTMLSelectElement,wrapper:HTMLElement,closeLegacy:()=>void){mountSelect(native,wrapper,closeLegacy,true);}
// React Aria owns visible toggle buttons. The native select remains the only
// named control and the only source used by FormData/draft/revision logic.
function mountSegments(native:HTMLSelectElement,wrapper:HTMLElement,label:string){
  const host=document.createElement("div");
  host.dataset.boarduiReactRoot="SegmentedControl";
  host.className="bui-segment-host";
  wrapper.append(host);
  const root=createRoot(host);
  observeUnmounts();
  const keyFor=(value:string)=>"native:"+value;
  const draw=()=>{
    if(!host.isConnected)return;
    const items=[...native.options].map(o=>({id:keyFor(o.value),value:o.value,label:o.textContent||o.value,disabled:o.disabled}));
    const selected=items.find(o=>o.value===native.value);
    root.render(<I18nProvider locale="pl-PL"><SegmentedControl
      aria-label={label}
      className="bui-segment-group"
      isDisabled={native.disabled}
      selectedKeys={selected?[selected.id]:[]}
      onSelectionChange={keys=>{
        const item=items.find(o=>keys.has(o.id)&&!o.disabled);
        if(!item||item.value===native.value)return;
        native.value=item.value;
        native.dispatchEvent(new Event("input",{bubbles:true}));
        if(native.isConnected)native.dispatchEvent(new Event("change",{bubbles:true}));
      }}
    >{items.map(item=><SegmentedControlItem key={item.id} id={item.id} data-value={item.value} isDisabled={item.disabled} className="bui-segment-item">{item.label}</SegmentedControlItem>)}</SegmentedControl></I18nProvider>);
  };
  const invalid=()=>host.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus();
  native.addEventListener("input",draw);native.addEventListener("change",draw);native.addEventListener("invalid",invalid);
  (native as HTMLSelectElement & {_skSync?:()=>void})._skSync=draw;
  const changes=new MutationObserver(draw);
  changes.observe(native,{attributes:true,childList:true,subtree:true,characterData:true,attributeFilter:["disabled","selected","label","value"]});
  mounted.set(host,{root,cleanup:()=>{changes.disconnect();native.removeEventListener("input",draw);native.removeEventListener("change",draw);native.removeEventListener("invalid",invalid);}});
  draw();
}
// Export the genuine upstream components for staged migration; existing native workflow
// components remain owned by app.js, never by two renderers at the same time.
(globalThis as any).SkedioBoardUIReact={mountRole,mountSelect,mountSegments,Button,Chip,Counter,source:"c87984b6bb7cb691a1cd560e9ae2a75a7ffb6c89"};
