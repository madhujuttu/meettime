"""
Auto-Join Service for MeetTime V3.
Monitors opened meeting tabs/windows (Google Meet, Zoom, Microsoft Teams)
and automatically detects and activates 'Join now', 'Ask to join', or 'Join meeting'
links once the page lobby finishes loading.
"""
import os
import sys
import time
import logging
import threading
from typing import Optional, Callable, List, Tuple, Any

logger = logging.getLogger("MeetTime.AutoJoin")

# Ensure services/_com_gen is registered for comtypes
_gen_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_com_gen")
if os.path.isdir(_gen_dir):
    if _gen_dir not in sys.path:
        sys.path.insert(0, _gen_dir)
    try:
        import comtypes
        import comtypes.gen
        if _gen_dir not in comtypes.gen.__path__:
            comtypes.gen.__path__.append(_gen_dir)
    except Exception as _e_gen:
        logger.debug(f"comtypes gen path configuration: {_e_gen}")


class AutoJoinService:
    """
    Background automated watcher that detects meeting lobby 'Join now' or 'Ask to join'
    actions using Windows UIAutomation and native Windows interaction.
    """
    PRIMARY_TARGETS: List[str] = [
        "Ask to join",
        "Ask to Join",
        "ask to join",
        "Join now",
        "Join Now",
        "join now",
        "Switch here",
        "Switch Here",
        "switch here",
        "Join meeting",
        "Join Meeting",
        "join meeting",
        "Ask to join call",
        "Ask to join meeting",
        "Join anyway",
        "Join call",
        "Join",
        "JOIN"
    ]

    STEPPING_TARGETS: List[str] = [
        "Continue on this browser",
        "Continue on this Browser",
        "Join on the web instead",
        "Join from your browser",
        "Launch Meeting",
        "Dismiss",
        "Continue without microphone",
        "Continue without camera"
    ]

    # Active watcher threads management
    _watchers: List[threading.Thread] = []
    _stop_events: List[threading.Event] = []
    _lock: threading.Lock = threading.Lock()

    @classmethod
    def is_primary_target(cls, name: str) -> bool:
        """Check if an element name represents a primary join action."""
        if not name or not isinstance(name, str):
            return False
        clean = name.strip().lower()
        if clean in [t.lower() for t in cls.PRIMARY_TARGETS]:
            return True
        return any(t in clean for t in ["ask to join", "join now", "join meeting", "join call"])

    @classmethod
    def is_stepping_target(cls, name: str) -> bool:
        """Check if an element name represents a stepping action (e.g. web client prompt)."""
        if not name or not isinstance(name, str):
            return False
        clean = name.strip().lower()
        return any(clean == t.lower() for t in cls.STEPPING_TARGETS)

    @classmethod
    def is_ask_to_join(cls, name: str) -> bool:
        """Check if action is 'Ask to join', which requires host admission."""
        if not name or not isinstance(name, str):
            return False
        return "ask to join" in name.strip().lower()

    @classmethod
    def _evaluate_candidate(cls, elem: Any) -> Tuple[int, str, int, int]:
        """
        Evaluate element suitability as a meeting join button.
        Returns (score, clean_name, cx, cy). Score <= 0 means rejected.
        Filters out browser tabs, title bars, and header elements.
        """
        if not elem:
            return 0, "", 0, 0

        try:
            name = (elem.CurrentName or "").strip()
            name_lower = name.lower()
            if not name:
                return 0, "", 0, 0

            ctrl_type = getattr(elem, "CurrentControlType", 0)
            # 50019 = TabItem, 50037 = TitleBar, 50034 = Header, 50010 = MenuBar, 50011 = MenuItem
            if ctrl_type in (50019, 50037, 50034, 50010, 50011):
                return 0, "", 0, 0

            rect = elem.CurrentBoundingRectangle
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            cx = (rect.left + rect.right) // 2
            cy = (rect.top + rect.bottom) // 2

            if w <= 10 or h <= 10:
                return 0, "", 0, 0

            # Reject anything in the top browser bar/tab area (top 80px)
            if rect.top < 80 and cy < 90:
                logger.debug(f"Rejected candidate '{name}' because it is in the browser header bar (cy={cy}).")
                return 0, "", 0, 0

            # Score by target priority
            score = 0
            if "ask to join" in name_lower:
                score = 120  # Highest priority for Google Meet
            elif "join now" in name_lower:
                score = 110
            elif "switch here" in name_lower:
                score = 105
            elif "join meeting" in name_lower or "join call" in name_lower:
                score = 90
            elif cls.is_stepping_target(name):
                score = 70
            elif name_lower in ("join", "join.") or ("join" in name_lower and len(name) <= 15):
                # Accept generic 'join' or short join phrases if inside page canvas
                if cy >= 120 and w >= 35:
                    score = 60
                else:
                    return 0, "", 0, 0
            else:
                return 0, "", 0, 0

            # Extra priority bonus for ButtonControlTypeId (50000) or HyperlinkControlTypeId (50005)
            if ctrl_type in (50000, 50005):
                score += 15

            return score, name, cx, cy
        except Exception:
            return 0, "", 0, 0

    @classmethod
    def build_condition(cls, client: Any, targets: List[str]):
        """Construct chained UIAutomation OrCondition for target button names."""
        from comtypes.gen import UIAutomationClient as uia
        conds = [client.CreatePropertyCondition(uia.UIA_NamePropertyId, t) for t in targets]
        if not conds:
            return client.CreateTrueCondition()
        combined = conds[0]
        for c in conds[1:]:
            combined = client.CreateOrCondition(combined, c)
        return combined

    @classmethod
    def force_foreground_window(cls, hwnd: int):
        """Forcefully bring window to foreground bypassing Windows background restrictions."""
        if not hwnd or sys.platform != "win32":
            return
        try:
            import win32gui, win32process, win32con
            cur_tid = win32process.GetCurrentThreadId()
            fg_hwnd = win32gui.GetForegroundWindow()
            fg_tid, _ = win32process.GetWindowThreadProcessId(fg_hwnd) if fg_hwnd else (0, 0)
            target_tid, _ = win32process.GetWindowThreadProcessId(hwnd)

            attached_fg = False
            attached_target = False
            if fg_tid and cur_tid != fg_tid:
                try:
                    win32process.AttachThreadInput(cur_tid, fg_tid, True)
                    attached_fg = True
                except Exception:
                    pass

            if target_tid and cur_tid != target_tid:
                try:
                    win32process.AttachThreadInput(cur_tid, target_tid, True)
                    attached_target = True
                except Exception:
                    pass

            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            win32gui.SetForegroundWindow(hwnd)
            win32gui.BringWindowToTop(hwnd)

            if attached_fg:
                try:
                    win32process.AttachThreadInput(cur_tid, fg_tid, False)
                except Exception:
                    pass
            if attached_target:
                try:
                    win32process.AttachThreadInput(cur_tid, target_tid, False)
                except Exception:
                    pass
            time.sleep(0.08)
        except Exception as e:
            logger.debug(f"force_foreground_window notice: {e}")

    @classmethod
    def perform_click(cls, elem: Any, hwnd: int = 0) -> Tuple[bool, str]:
        """
        Attempt to trigger the target element using UIAutomation InvokePattern,
        element focus + Enter keypress, and native physical cursor click.
        """
        from comtypes.gen import UIAutomationClient as uia

        # 1. Force browser window to the foreground
        target_hwnd = getattr(elem, "CurrentNativeWindowHandle", 0) or hwnd
        cls.force_foreground_window(target_hwnd)

        # 2. Get bounding box center
        cx, cy = 0, 0
        try:
            rect = elem.CurrentBoundingRectangle
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w > 0 and h > 0:
                cx = (rect.left + rect.right) // 2
                cy = (rect.top + rect.bottom) // 2
        except Exception:
            pass

        invoked = False

        # 3. Focus the element so DOM receives keyboard/click events
        try:
            elem.SetFocus()
            time.sleep(0.05)
        except Exception as e_foc:
            logger.debug(f"elem.SetFocus notice: {e_foc}")

        # 4. Attempt UIAutomation InvokePattern
        try:
            inv = elem.GetCurrentPattern(uia.UIA_InvokePatternId)
            if inv and bool(inv):
                inv_p = inv.QueryInterface(uia.IUIAutomationInvokePattern)
                inv_p.Invoke()
                logger.info("Activated target via UIAutomation InvokePattern.")
                invoked = True
        except Exception as e_inv:
            logger.debug(f"UIAutomation InvokePattern not available: {e_inv}")

        # 5. Dual physical mouse click to ensure web event listener fires
        clicked = False
        if cx > 0 and cy >= 80 and sys.platform == "win32":
            try:
                import win32api, win32con
                win32api.SetCursorPos((cx, cy))
                time.sleep(0.06)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                time.sleep(0.06)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                logger.info(f"Activated target via physical mouse click at ({cx}, {cy}).")
                clicked = True
            except Exception as e_click:
                logger.debug(f"Mouse click failed: {e_click}")

        # 6. Keyboard Enter key fallback to trigger focused button in DOM
        if sys.platform == "win32":
            try:
                import win32api, win32con
                win32api.keybd_event(win32con.VK_RETURN, 0, 0, 0)
                time.sleep(0.04)
                win32api.keybd_event(win32con.VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)
                logger.info("Dispatched Enter keypress on focused element.")
            except Exception as e_key:
                logger.debug(f"Keypress dispatch notice: {e_key}")

        if clicked or invoked:
            return True, "invoke+mouse+key" if (invoked and clicked) else ("mouse" if clicked else "invoke")

        return False, "none"

    @classmethod
    def _run_watcher(
        cls,
        url: str,
        platform: str,
        meeting_name: str,
        timeout: float,
        stop_event: threading.Event,
        callback: Optional[Callable[[bool, str], None]] = None
    ):
        """Worker thread executing UIAutomation polling loop with candidate scoring."""
        logger.info(f"Auto-Join watcher started for '{meeting_name}' (platform: {platform}, timeout: {timeout}s)")
        
        # Extract meeting code to prioritize correct browser tab/window
        meeting_code = ""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split("/") if p]
            if path_parts:
                meeting_code = path_parts[-1].lower()
        except Exception:
            pass

        # Give browser initial load grace period
        initial_wait = 1.5
        waited = 0.0
        while waited < initial_wait:
            if stop_event.is_set():
                return
            time.sleep(0.3)
            waited += 0.3

        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    import ctypes
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass

        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception as e_com:
            logger.error(f"COM initialization failed: {e_com}")
            return

        try:
            import comtypes.client
            try:
                from comtypes.gen import UIAutomationClient as uia
            except Exception:
                try:
                    uia = comtypes.client.GetModule("UIAutomationCore.dll")
                except Exception:
                    from comtypes.gen import UIAutomationClient as uia

            client = comtypes.client.CreateObject(uia.CUIAutomation)
            all_targets = cls.PRIMARY_TARGETS + cls.STEPPING_TARGETS
            combined_cond = cls.build_condition(client, all_targets)

            # Match Button (50000), Custom (50025) role="button", or Hyperlink (50005)
            btn_cond = client.CreateOrCondition(
                client.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_ButtonControlTypeId),
                client.CreateOrCondition(
                    client.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_CustomControlTypeId),
                    client.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_HyperlinkControlTypeId)
                )
            )

            start_time = time.time()
            stepped_targets_clicked = set()

            while (time.time() - start_time) < timeout:
                if stop_event.is_set():
                    logger.info("Auto-Join watcher stopped via cancellation event.")
                    return

                best_candidate = None  # (score, elem, name, hwnd, cx, cy)

                # 1. Enumerate candidate browser windows
                hwnds = []
                if sys.platform == "win32":
                    try:
                        import win32gui, win32con
                        def _enum(h, _):
                            if win32gui.IsWindowVisible(h):
                                title = win32gui.GetWindowText(h)
                                cls_name = win32gui.GetClassName(h)
                                if "Chrome_WidgetWin" in cls_name or "Mozilla" in cls_name:
                                    hwnds.append(h)
                                elif any(k in title.lower() for k in ["meet", "zoom", "teams", "browser"]):
                                    hwnds.append(h)
                        win32gui.EnumWindows(_enum, None)

                        # Sort: prioritize windows whose title matches meeting code or platform
                        def _win_priority(h):
                            try:
                                t = win32gui.GetWindowText(h).lower()
                                if meeting_code and meeting_code in t:
                                    return 0
                                if "meet" in t or "zoom" in t or "teams" in t:
                                    return 1
                            except Exception:
                                pass
                            return 2

                        hwnds.sort(key=_win_priority)

                        # Elevate candidate browser window to ensure Chromium renders DOM & builds accessibility tree
                        if hwnds:
                            cls.force_foreground_window(hwnds[0])
                    except Exception:
                        pass

                # Scan candidate windows
                for h in hwnds:
                    if stop_event.is_set():
                        return
                    try:
                        # If window is minimized, restore it so Chromium generates DOM accessibility nodes
                        if sys.platform == "win32":
                            try:
                                import win32gui, win32con
                                if win32gui.IsIconic(h):
                                    win32gui.ShowWindow(h, win32con.SW_RESTORE)
                            except Exception:
                                pass

                        elem_win = client.ElementFromHandle(h)
                        if not elem_win or not bool(elem_win):
                            continue

                        # Pass A: Search via combined target names
                        found_all = elem_win.FindAll(uia.TreeScope_Descendants, combined_cond)
                        if found_all and bool(found_all):
                            for idx in range(found_all.Length):
                                cand_el = found_all.GetElement(idx)
                                sc, nm, cx, cy = cls._evaluate_candidate(cand_el)
                                if sc > 0:
                                    if best_candidate is None or sc > best_candidate[0]:
                                        best_candidate = (sc, cand_el, nm, h, cx, cy)

                        # Pass B: Fallback search over all Button controls to catch dynamic text
                        if best_candidate is None or best_candidate[0] < 90:
                            all_btns = elem_win.FindAll(uia.TreeScope_Descendants, btn_cond)
                            if all_btns and bool(all_btns):
                                for idx in range(all_btns.Length):
                                    b_el = all_btns.GetElement(idx)
                                    sc, nm, cx, cy = cls._evaluate_candidate(b_el)
                                    if sc > 0:
                                        if best_candidate is None or sc > best_candidate[0]:
                                            best_candidate = (sc, b_el, nm, h, cx, cy)
                                            if sc >= 120:  # Highest possible score ("Ask to join")
                                                break

                        # If top-tier button found in this window, no need to check other windows
                        if best_candidate and best_candidate[0] >= 110:
                            break

                    except Exception as e_scan:
                        logger.debug(f"Error scanning hwnd {h}: {e_scan}")
                        continue

                # 2. If not found in candidate windows, query desktop root element
                if best_candidate is None:
                    try:
                        root = client.GetRootElement()
                        found_root = root.FindAll(uia.TreeScope_Descendants, combined_cond)
                        if found_root and bool(found_root):
                            for idx in range(found_root.Length):
                                cand_el = found_root.GetElement(idx)
                                sc, nm, cx, cy = cls._evaluate_candidate(cand_el)
                                if sc > 0:
                                    if best_candidate is None or sc > best_candidate[0]:
                                        best_candidate = (sc, cand_el, nm, 0, cx, cy)
                    except Exception:
                        pass

                # 3. Process matched button if found
                if best_candidate:
                    score, matched_elem, name_clean, matched_hwnd, cx, cy = best_candidate
                    logger.info(f"Auto-Join selected target candidate: '{name_clean}' (score={score}, pos=({cx}, {cy}))")

                    if cls.is_stepping_target(name_clean):
                        if name_clean not in stepped_targets_clicked:
                            stepped_targets_clicked.add(name_clean)
                            cls.perform_click(matched_elem, matched_hwnd)
                            logger.info(f"Clicked stepping link '{name_clean}'. Continuing watcher for Join now/Ask to join...")
                            time.sleep(1.5)
                            continue

                    elif cls.is_primary_target(name_clean) or score >= 90:
                        success, method = cls.perform_click(matched_elem, matched_hwnd)
                        if success:
                            is_ask = cls.is_ask_to_join(name_clean)
                            
                            # Verification check: wait 1.0s and verify if button state changed
                            time.sleep(1.0)
                            try:
                                curr_name = (matched_elem.CurrentName or "").strip().lower()
                                if curr_name == name_clean.lower():
                                    logger.info(f"Target '{name_clean}' still present after 1.0s, applying secondary click...")
                                    cls.perform_click(matched_elem, matched_hwnd)
                                    time.sleep(0.5)
                            except Exception:
                                # Element invalidation / unmounting implies state transition succeeded
                                pass

                            logger.info(
                                f"Auto-Join executed successfully for '{name_clean}' via {method}. "
                                f"({'Requires host approval' if is_ask else 'Direct entry'})."
                            )

                            # Desktop notification
                            try:
                                from services.notification_service import NotificationService
                                ns = NotificationService()
                                if is_ask:
                                    ns.show_toast(
                                        title=f"⚡ Requested to Join: {meeting_name or 'Meeting'}",
                                        message=f"MeetTime clicked '{name_clean}'. Waiting in lobby for host admission."
                                    )
                                else:
                                    ns.show_toast(
                                        title=f"⚡ Auto-Joined: {meeting_name or 'Meeting'}",
                                        message=f"MeetTime automatically clicked '{name_clean}'."
                                    )
                            except Exception as e_toast:
                                logger.debug(f"Notification display error: {e_toast}")

                            if callback:
                                try:
                                    callback(True, name_clean)
                                except Exception:
                                    pass
                            return

                # Interval between polls
                time.sleep(0.6)

            logger.info(f"Auto-Join watcher completed timeout ({timeout}s) without finding join action.")
            if callback:
                try:
                    callback(False, "")
                except Exception:
                    pass

        except Exception as e:
            logger.error(f"Error during Auto-Join watcher execution: {e}")
            if callback:
                try:
                    callback(False, str(e))
                except Exception:
                    pass
        finally:
            try:
                import pythoncom
                pythoncom.CoUninitialize()
            except Exception:
                pass

    @classmethod
    def start_watcher(
        cls,
        url: str,
        platform: str = "google_meet",
        meeting_name: str = "",
        timeout: float = 45.0,
        callback: Optional[Callable[[bool, str], None]] = None
    ) -> Optional[threading.Thread]:
        """
        Start an asynchronous background watcher thread to detect and click
        'Join now' or 'Ask to join' after a meeting URL is opened.
        """
        with cls._lock:
            stop_event = threading.Event()
            cls._stop_events.append(stop_event)

            t = threading.Thread(
                target=cls._run_watcher,
                args=(url, platform, meeting_name, timeout, stop_event, callback),
                daemon=True,
                name=f"AutoJoinWatcher-{meeting_name[:15]}"
            )
            cls._watchers.append(t)
            t.start()
            return t

    @classmethod
    def stop_all(cls):
        """Signal all active watchers to terminate immediately."""
        with cls._lock:
            for ev in cls._stop_events:
                ev.set()
            cls._stop_events.clear()
            cls._watchers.clear()
