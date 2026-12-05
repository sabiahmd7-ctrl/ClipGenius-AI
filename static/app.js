const $ = id => document.getElementById(id);
let selectedFile = null, currentJob = null, jobsDone = 0, pollTimer = null;
const views = ["home","upload","clips","settings"];
function showView(name){
  views.forEach(v => $(v+"View").classList.toggle("hidden",v!==name));
  document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===name));
  $("pageName").textContent = ({home:"Overview",upload:"Upload video",clips:"My clips",settings:"Settings"})[name];
  if(name==="clips") loadClips();
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.view)));
document.querySelectorAll("[data-goto]").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.goto)));
$("startUpload").onclick=()=>showView("upload");
$("browse").onclick=()=>$("fileInput").click();
$("dropzone").onclick=e=>{if(e.target.id!=="browse") $("fileInput").click()};
$("fileInput").onchange=e=>setFile(e.target.files[0]);
function setFile(file){
 if(!file)return;
 const allowed=["mp4","mov","mkv","webm","m4v"], ext=file.name.split(".").pop().toLowerCase();
 if(!allowed.includes(ext)){alert("Please choose an MP4, MOV, MKV, WEBM or M4V video.");return}
 if(file.size>2*1024*1024*1024){alert("This starter currently supports files up to 2 GB.");return}
 selectedFile=file;$("fileName").textContent=file.name;$("fileSize").textContent=(file.size/1024/1024).toFixed(1)+" MB";
 $("fileInfo").classList.remove("hidden");$("dropzone").classList.add("hidden");$("processBtn").disabled=false;
}
$("removeFile").onclick=()=>{selectedFile=null;$("fileInput").value="";$("fileInfo").classList.add("hidden");$("dropzone").classList.remove("hidden");$("processBtn").disabled=true};
const dz=$("dropzone");
["dragenter","dragover"].forEach(ev=>dz.addEventListener(ev,e=>{e.preventDefault();dz.classList.add("drag")}));
["dragleave","drop"].forEach(ev=>dz.addEventListener(ev,e=>{e.preventDefault();dz.classList.remove("drag")}));
dz.addEventListener("drop",e=>setFile(e.dataTransfer.files[0]));
$("processBtn").onclick=async()=>{
 if(!selectedFile)return;
 $("processBtn").disabled=true;$("processing").classList.remove("hidden");$("processError").classList.add("hidden");
 $("stage").textContent="Uploading video...";$("percent").textContent="0%";$("progressBar").style.width="0%";
 const data=new FormData();data.append("video",selectedFile);
 try{
  const res=await fetch("/api/upload",{method:"POST",body:data});const body=await res.json();
  if(!res.ok)throw new Error(body.detail||"Upload failed");
  currentJob=body.job_id;poll();
 }catch(e){showError(e.message)}
};
async function poll(){
 try{
  const res=await fetch("/api/jobs/"+currentJob);const j=await res.json();
  $("stage").textContent=j.stage||"Processing";$("percent").textContent=(j.progress||0)+"%";$("progressBar").style.width=(j.progress||0)+"%";
  if(j.status==="completed"){
   jobsDone++;$("stage").textContent="Your clips are ready!";$("processError").classList.add("hidden");
   selectedFile=null;$("fileInput").value="";$("fileInfo").classList.add("hidden");$("dropzone").classList.remove("hidden");$("processBtn").disabled=true;
   updateStats();loadClips();return;
  }
  if(j.status==="failed"){showError(j.error||"Processing failed");return}
  pollTimer=setTimeout(poll,1800);
 }catch(e){showError("Could not check processing status: "+e.message)}
}
function showError(msg){$("processError").textContent=msg;$("processError").classList.remove("hidden");$("stage").textContent="Something went wrong";$("processBtn").disabled=false}
async function loadClips(){
 try{
  const res=await fetch("/api/clips"),clips=await res.json();
  $("clipCount").textContent=clips.length;$("statClips").textContent=clips.length;$("statJobs").textContent=jobsDone;
  $("clipsEmpty").classList.toggle("hidden",clips.length>0);
  $("clipsGrid").innerHTML=clips.map(c=>`<article class="clip-card"><video controls preload="metadata" src="${c.url}"></video><div class="clip-info"><b>${c.title} · ${c.start}s–${c.end}s</b><p>${escapeHtml(c.transcript||"No transcript text available.")}</p><div class="clip-actions"><a href="${c.url}" download="${c.id}.mp4">↓ Video</a><a href="/clips/${c.id}/captions" download="${c.id}.srt">↓ Captions</a></div></div></article>`).join("");
  $("recentClips").innerHTML=clips.length?clips.slice(-3).reverse().map(c=>`<div class="recent-row"><b>${c.title}</b><span>${c.start}s–${c.end}s</span></div>`).join(""):$("recentClips").innerHTML;
 }catch(e){console.error(e)}
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function updateStats(){$("statJobs").textContent=jobsDone}
loadClips();
