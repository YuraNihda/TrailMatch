// Default: sessionStorage (cleared on tab close). "Remember me" keeps the token in localStorage so the
// user stays signed in after closing the browser. Both are XSS-exposed (trade-off documented in README),
// so we never render raw HTML and ship a strict CSP. httpOnly cookie is a post-MVP backend change.
const KEY = "tm_token";
export const tokenStore = {
  get(): string | null {
    try { return sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY); } catch { return null; }
  },
  set(t: string, remember = false) {
    try {
      this.clear();
      (remember ? localStorage : sessionStorage).setItem(KEY, t);
    } catch { /* storage unavailable */ }
  },
  clear() {
    try { sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); } catch { /* ignore */ }
  },
};
