import {API_BASE} from './config.js';
let csrfToken = null;
export class ApiError extends Error { constructor(message,status){super(message);this.status=status;} }
export function setCsrf(value){csrfToken=value||null;}
export async function api(path,{method='GET',body,signal}={}) {
  const headers={Accept:'application/json'};
  if(body!==undefined && !(body instanceof FormData)) headers['Content-Type']='application/json';
  if(csrfToken && !['GET','HEAD'].includes(method)) headers['X-CSRF-Token']=csrfToken;
  let response;
  try { response=await fetch(API_BASE.replace(/\/$/,'')+path,{method,headers,credentials:'include',signal,body:body===undefined?undefined:body instanceof FormData?body:JSON.stringify(body)}); }
  catch(error){if(error.name==='AbortError')throw error;throw new ApiError('Cannot reach the ArenaAI API. Check the server and API configuration.',0);}
  if(response.status===204)return null;
  const isJson=(response.headers.get('content-type')||'').includes('json');
  const data=isJson?await response.json():null;
  if(!response.ok){const detail=data?.detail||data?.message;throw new ApiError(typeof detail==='string'?detail:Array.isArray(detail)?detail.map(x=>x.msg).join('; '):`Request failed (${response.status}).`,response.status);}
  if(!isJson)throw new ApiError('The API returned an unexpected response. Check the API URL.',response.status);
  return data;
}
