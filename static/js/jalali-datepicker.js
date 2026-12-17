(function (global) {
    'use strict';

    var MONTH_NAMES = [
        'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
        'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'
    ];
    var WEEKDAY_SHORT = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'];
    var PERSIAN_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];

    function toPersianDigits(val) {
        return String(val == null ? '' : val).replace(/[0-9]/g, function (d) {
            return PERSIAN_DIGITS[Number(d)];
        });
    }

    function toAsciiDigits(val) {
        return String(val == null ? '' : val)
            .replace(/[۰-۹]/g, function (d) { return String(d.charCodeAt(0) - 0x06F0); })
            .replace(/[٠-٩]/g, function (d) { return String(d.charCodeAt(0) - 0x0660); });
    }

    function div(a, b) {
        return Math.trunc(a / b);
    }

    function mod(a, b) {
        return a - Math.trunc(a / b) * b;
    }

    // Exact Jalaali calendar breaks (Behdad Esfahbod / jalaali-js) matching Iranian official calendar
    var BREAKS = [
        -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
        1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178
    ];

    function jalCal(jy) {
        var bl = BREAKS.length;
        var gy = jy + 621;
        var leapJ = -14;
        var jp = BREAKS[0];
        var jm, jump, leap, leapG, march, n, i;

        if (jy < jp || jy >= BREAKS[bl - 1]) {
            throw new Error('Invalid Jalali year ' + jy);
        }
        for (i = 1; i < bl; i += 1) {
            jm = BREAKS[i];
            jump = jm - jp;
            if (jy < jm) break;
            leapJ = leapJ + div(jump, 33) * 8 + div(mod(jump, 33), 4);
            jp = jm;
        }
        n = jy - jp;
        leapJ = leapJ + div(n, 33) * 8 + div(mod(n, 33) + 3, 4);
        if (mod(jump, 33) === 4 && jump - n === 4) {
            leapJ += 1;
        }
        leapG = div(gy, 4) - div((div(gy, 100) + 1) * 3, 4) - 150;
        march = 20 + leapJ - leapG;
        if (jump - n < 6) {
            n = n - jump + div(jump + 4, 33) * 33;
        }
        leap = mod(mod(n + 1, 33) - 1, 4);
        if (leap === -1) leap = 4;
        return { leap: leap, gy: gy, march: march };
    }

    function isLeapJalaliYear(jy) {
        return jalCal(jy).leap === 0;
    }

    function jalaaliMonthLength(jy, jm) {
        if (jm <= 6) return 31;
        if (jm <= 11) return 30;
        return isLeapJalaliYear(jy) ? 30 : 29;
    }

    function g2d(gy, gm, gd) {
        var d = div((gy + div(gm - 8, 6) + 100100) * 1461, 4)
            + div(153 * mod(gm + 9, 12) + 2, 5)
            + gd - 34840408;
        d = d - div(div(gy + 100100 + div(gm - 8, 6), 100) * 3, 4) + 752;
        return d;
    }

    function d2g(jdn) {
        var j = 4 * jdn + 139361631;
        j = j + div(div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908;
        var i = div(mod(j, 1461), 4) * 5 + 308;
        var gd = div(mod(i, 153), 5) + 1;
        var gm = mod(div(i, 153), 12) + 1;
        var gy = div(j, 1461) - 100100 + div(8 - gm, 6);
        return { gy: gy, gm: gm, gd: gd };
    }

    function j2d(jy, jm, jd) {
        var r = jalCal(jy);
        return g2d(r.gy, 3, r.march) + (jm - 1) * 31 - div(jm, 7) * (jm - 7) + jd - 1;
    }

    function d2j(jdn) {
        var gy = d2g(jdn).gy;
        var jy = gy - 621;
        var r = jalCal(jy);
        var jdn1f = g2d(gy, 3, r.march);
        var jd, jm, k = jdn - jdn1f;
        if (k >= 0) {
            if (k <= 185) {
                jm = 1 + div(k, 31);
                jd = mod(k, 31) + 1;
                return { jy: jy, jm: jm, jd: jd };
            } else {
                k -= 186;
            }
        } else {
            jy -= 1;
            k += 179;
            if (r.leap === 1) k += 1;
        }
        jm = 7 + div(k, 30);
        jd = mod(k, 30) + 1;
        return { jy: jy, jm: jm, jd: jd };
    }

    function toGregorian(jy, jm, jd) {
        return d2g(j2d(jy, jm, jd));
    }

    function toJalali(gy, gm, gd) {
        return d2j(g2d(gy, gm, gd));
    }

    function isValidJalali(jy, jm, jd) {
        return jy >= 1200 && jy <= 1600 && jm >= 1 && jm <= 12 && jd >= 1 && jd <= jalaaliMonthLength(jy, jm);
    }

    function pad2(n) {
        return n < 10 ? '0' + n : String(n);
    }

    function formatIso(gy, gm, gd) {
        return String(gy) + '-' + pad2(gm) + '-' + pad2(gd);
    }

    function parseIso(isoStr) {
        if (!isoStr || !/^\d{4}-\d{2}-\d{2}$/.test(String(isoStr).trim())) return null;
        var p = String(isoStr).trim().split('-').map(Number);
        var dt = new Date(Date.UTC(p[0], p[1] - 1, p[2]));
        if (dt.getUTCFullYear() !== p[0] || dt.getUTCMonth() + 1 !== p[1] || dt.getUTCDate() !== p[2]) return null;
        return { gy: p[0], gm: p[1], gd: p[2] };
    }

    function formatJalaliStr(jy, jm, jd, persian) {
        var s = String(jy) + '/' + pad2(jm) + '/' + pad2(jd);
        return persian ? toPersianDigits(s) : s;
    }

    function parseInputToIso(rawVal) {
        var ascii = toAsciiDigits(rawVal).trim();
        if (!ascii) return '';
        var m = ascii.match(/^(\d{4})[\/-](\d{1,2})[\/-](\d{1,2})$/);
        if (!m) return '';
        var y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
        if (y >= 1200 && y <= 1600) {
            if (!isValidJalali(y, mo, d)) return '';
            var g = toGregorian(y, mo, d);
            return formatIso(g.gy, g.gm, g.gd);
        }
        if (y >= 1900 && y <= 2200) {
            var dt = new Date(Date.UTC(y, mo - 1, d));
            if (dt.getUTCFullYear() === y && dt.getUTCMonth() + 1 === mo && dt.getUTCDate() === d) {
                return formatIso(y, mo, d);
            }
        }
        return '';
    }

    function isoToJalaliDisplay(isoStr) {
        var g = parseIso(isoStr);
        if (!g) return '';
        var j = toJalali(g.gy, g.gm, g.gd);
        return formatJalaliStr(j.jy, j.jm, j.jd, true);
    }

    function addDaysIso(isoStr, days) {
        var g = parseIso(isoStr);
        if (!g) return '';
        var dt = new Date(Date.UTC(g.gy, g.gm - 1, g.gd + days));
        return dt.toISOString().slice(0, 10);
    }

    // Weekday index in Jalali grid: Saturday=0 ... Friday=6
    function jalaliWeekdayIndex(jy, jm, jd) {
        var g = toGregorian(jy, jm, jd);
        var dt = new Date(Date.UTC(g.gy, g.gm - 1, g.gd));
        // JS getUTCDay(): Sun=0, Mon=1, ..., Sat=6 -> Sat=0, Sun=1, ..., Fri=6
        return (dt.getUTCDay() + 1) % 7;
    }

    function syncInputDataset(input) {
        var iso = parseInputToIso(input.value);
        input.dataset.gregorianValue = iso;
        return iso;
    }

    var activePopup = null;
    var activeInput = null;
    var activeTrigger = null;

    function closePopup(restoreFocus) {
        if (activePopup && activePopup.parentNode) {
            activePopup.parentNode.removeChild(activePopup);
        }
        if (activeTrigger) {
            activeTrigger.setAttribute('aria-expanded', 'false');
        }
        if (restoreFocus && activeInput) {
            activeInput.focus();
        }
        activePopup = null;
        activeInput = null;
        activeTrigger = null;
    }

    function createCalendarPopup(input, triggerBtn) {
        closePopup(false);

        var minIso = input.dataset.minGregorian || '';
        var maxIso = input.dataset.maxGregorian || '';
        var selectedIso = syncInputDataset(input);

        var baseIso = selectedIso || minIso;
        var baseG = parseIso(baseIso);
        var now = new Date();
        var viewJ = baseG
            ? toJalali(baseG.gy, baseG.gm, baseG.gd)
            : toJalali(now.getFullYear(), now.getMonth() + 1, now.getDate());

        var viewYear = viewJ.jy;
        var viewMonth = viewJ.jm;

        var popup = document.createElement('div');
        popup.className = 'rahsepar-jdp-popup shadow-lg';
        popup.setAttribute('role', 'dialog');
        popup.setAttribute('aria-modal', 'true');
        popup.setAttribute('aria-label', 'انتخابگر تاریخ شمسی');
        popup.dir = 'rtl';

        function renderMonth() {
            popup.innerHTML = '';

            var header = document.createElement('div');
            header.className = 'rahsepar-jdp-header';

            var prevBtn = document.createElement('button');
            prevBtn.type = 'button';
            prevBtn.className = 'rahsepar-jdp-nav';
            prevBtn.setAttribute('aria-label', 'ماه قبل');
            prevBtn.innerHTML = '<i class="bi bi-chevron-right" aria-hidden="true"></i>';
            prevBtn.addEventListener('click', function (ev) {
                ev.stopPropagation();
                viewMonth -= 1;
                if (viewMonth < 1) { viewMonth = 12; viewYear -= 1; }
                renderMonth();
                positionPopup();
            });

            var title = document.createElement('div');
            title.className = 'rahsepar-jdp-title';
            title.textContent = MONTH_NAMES[viewMonth - 1] + ' ' + toPersianDigits(viewYear);

            var nextBtn = document.createElement('button');
            nextBtn.type = 'button';
            nextBtn.className = 'rahsepar-jdp-nav';
            nextBtn.setAttribute('aria-label', 'ماه بعد');
            nextBtn.innerHTML = '<i class="bi bi-chevron-left" aria-hidden="true"></i>';
            nextBtn.addEventListener('click', function (ev) {
                ev.stopPropagation();
                viewMonth += 1;
                if (viewMonth > 12) { viewMonth = 1; viewYear += 1; }
                renderMonth();
                positionPopup();
            });

            header.appendChild(prevBtn);
            header.appendChild(title);
            header.appendChild(nextBtn);
            popup.appendChild(header);

            var weekdays = document.createElement('div');
            weekdays.className = 'rahsepar-jdp-weekdays';
            WEEKDAY_SHORT.forEach(function (w) {
                var span = document.createElement('span');
                span.textContent = w;
                weekdays.appendChild(span);
            });
            popup.appendChild(weekdays);

            var grid = document.createElement('div');
            grid.className = 'rahsepar-jdp-grid';
            grid.setAttribute('role', 'grid');

            var firstOffset = jalaliWeekdayIndex(viewYear, viewMonth, 1);
            for (var e = 0; e < firstOffset; e += 1) {
                var empty = document.createElement('span');
                empty.className = 'rahsepar-jdp-empty';
                grid.appendChild(empty);
            }

            var daysInMonth = jalaaliMonthLength(viewYear, viewMonth);
            var todayG = toJalali(now.getFullYear(), now.getMonth() + 1, now.getDate());
            var todayIso = formatIso(now.getFullYear(), now.getMonth() + 1, now.getDate());

            var firstEnabledBtn = null;
            var selectedBtn = null;

            for (var d = 1; d <= daysInMonth; d += 1) {
                (function (dayNum) {
                    var g = toGregorian(viewYear, viewMonth, dayNum);
                    var iso = formatIso(g.gy, g.gm, g.gd);
                    var disabled = Boolean((minIso && iso < minIso) || (maxIso && iso > maxIso));

                    var btn = document.createElement('button');
                    btn.type = 'button';
                    btn.className = 'rahsepar-jdp-day tabular-nums';
                    btn.textContent = toPersianDigits(dayNum);
                    btn.dataset.iso = iso;
                    btn.setAttribute('aria-label', toPersianDigits(dayNum) + ' ' + MONTH_NAMES[viewMonth - 1] + ' ' + toPersianDigits(viewYear));
                    if (iso === todayIso) btn.classList.add('is-today');
                    if (iso === selectedIso) {
                        btn.classList.add('is-selected');
                        selectedBtn = btn;
                    }
                    if (disabled) {
                        btn.disabled = true;
                        btn.classList.add('is-disabled');
                    } else {
                        if (!firstEnabledBtn) firstEnabledBtn = btn;
                        btn.addEventListener('click', function () {
                            input.value = formatJalaliStr(viewYear, viewMonth, dayNum, true);
                            input.dataset.gregorianValue = iso;
                            closePopup(true);
                            input.dispatchEvent(new Event('change', { bubbles: true }));
                        });
                    }
                    grid.appendChild(btn);
                })(d);
            }
            popup.appendChild(grid);

            var footer = document.createElement('div');
            footer.className = 'rahsepar-jdp-footer';
            var clearBtn = document.createElement('button');
            clearBtn.type = 'button';
            clearBtn.className = 'btn btn-slate btn-sm py-0 px-2';
            clearBtn.textContent = 'پاک کردن';
            clearBtn.addEventListener('click', function () {
                input.value = '';
                input.dataset.gregorianValue = '';
                closePopup(true);
                input.dispatchEvent(new Event('change', { bubbles: true }));
            });
            var closeBtn = document.createElement('button');
            closeBtn.type = 'button';
            closeBtn.className = 'btn btn-outline-primary btn-sm py-0 px-2';
            closeBtn.textContent = 'بستن';
            closeBtn.addEventListener('click', function () { closePopup(true); });
            footer.appendChild(clearBtn);
            footer.appendChild(closeBtn);
            popup.appendChild(footer);

            var focusTarget = selectedBtn || firstEnabledBtn || nextBtn;
            if (focusTarget) {
                setTimeout(function () { focusTarget.focus(); }, 0);
            }
        }

        popup.addEventListener('keydown', function (ev) {
            if (ev.key === 'Escape') {
                ev.preventDefault();
                closePopup(true);
                return;
            }
            var focused = document.activeElement;
            if (!focused || !focused.classList.contains('rahsepar-jdp-day')) return;
            var days = Array.prototype.slice.call(popup.querySelectorAll('.rahsepar-jdp-day:not(:disabled)'));
            var idx = days.indexOf(focused);
            if (idx === -1) return;
            var nextIdx = -1;
            if (ev.key === 'ArrowLeft') nextIdx = Math.min(days.length - 1, idx + 1);
            else if (ev.key === 'ArrowRight') nextIdx = Math.max(0, idx - 1);
            else if (ev.key === 'ArrowDown') nextIdx = Math.min(days.length - 1, idx + 7);
            else if (ev.key === 'ArrowUp') nextIdx = Math.max(0, idx - 7);
            if (nextIdx >= 0 && days[nextIdx]) {
                ev.preventDefault();
                days[nextIdx].focus();
            }
        });

        popup.addEventListener('click', function (ev) {
            ev.stopPropagation();
        });

        function positionPopup() {
            var rect = input.getBoundingClientRect();
            var popupWidth = Math.min(290, window.innerWidth - 16);
            popup.style.width = popupWidth + 'px';
            var popupHeight = popup.offsetHeight || 290;
            var spaceBelow = window.innerHeight - rect.bottom;
            var spaceAbove = rect.top;
            var top = (spaceBelow < popupHeight + 12 && spaceAbove > spaceBelow)
                ? Math.max(8, window.scrollY + rect.top - popupHeight - 6)
                : (window.scrollY + rect.bottom + 6);
            var left = window.scrollX + rect.right - popupWidth;
            if (left < 8) left = 8;
            if (left + popupWidth > window.scrollX + window.innerWidth - 8) {
                left = Math.max(8, window.scrollX + window.innerWidth - popupWidth - 8);
            }
            popup.style.top = top + 'px';
            popup.style.left = left + 'px';
        }

        renderMonth();
        document.body.appendChild(popup);
        activePopup = popup;
        activeInput = input;
        activeTrigger = triggerBtn;
        if (triggerBtn) triggerBtn.setAttribute('aria-expanded', 'true');
        positionPopup();
    }

    function enhanceJalaliInput(input) {
        if (!input || input.dataset.jdpEnhanced) return;
        input.dataset.jdpEnhanced = '1';
        syncInputDataset(input);

        var parent = input.parentNode;
        var wrap = document.createElement('div');
        wrap.className = 'input-group rahsepar-jdp-group';
        parent.insertBefore(wrap, input);
        wrap.appendChild(input);

        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'btn btn-slate rahsepar-jdp-btn';
        btn.setAttribute('aria-label', 'باز کردن تقویم شمسی');
        btn.setAttribute('aria-expanded', 'false');
        btn.innerHTML = '<i class="bi bi-calendar3" aria-hidden="true"></i>';
        wrap.appendChild(btn);

        btn.addEventListener('click', function (ev) {
            ev.stopPropagation();
            if (activeInput === input && activePopup) {
                closePopup(false);
            } else {
                createCalendarPopup(input, btn);
            }
        });

        input.addEventListener('blur', function () {
            var iso = syncInputDataset(input);
            if (iso) {
                input.value = isoToJalaliDisplay(iso);
            }
        });

        input.addEventListener('change', function () {
            var iso = syncInputDataset(input);
            if (iso) {
                input.value = isoToJalaliDisplay(iso);
            }
        });

        input.addEventListener('keydown', function (ev) {
            if (ev.key === 'ArrowDown' && ev.altKey) {
                ev.preventDefault();
                createCalendarPopup(input, btn);
            }
        });
    }

    function initAll() {
        var inputs = document.querySelectorAll('input[data-jalali-picker="1"]');
        inputs.forEach(enhanceJalaliInput);
    }

    if (typeof document !== 'undefined') {
        document.addEventListener('click', function (ev) {
            if (
                activePopup
                && document.contains(ev.target)
                && !activePopup.contains(ev.target)
                && ev.target !== activeInput
                && (!activeTrigger || !activeTrigger.contains(ev.target))
            ) {
                closePopup(false);
            }
        });
        document.addEventListener('keydown', function (ev) {
            if (ev.key === 'Escape' && activePopup) {
                ev.preventDefault();
                closePopup(true);
            }
        });
        document.addEventListener('DOMContentLoaded', initAll);
    }

    global.RahseparJalali = {
        toPersianDigits: toPersianDigits,
        toAsciiDigits: toAsciiDigits,
        toGregorian: toGregorian,
        toJalali: toJalali,
        isLeapJalaliYear: isLeapJalaliYear,
        jalaaliMonthLength: jalaaliMonthLength,
        parseInputToIso: parseInputToIso,
        isoToJalaliDisplay: isoToJalaliDisplay,
        addDaysIso: addDaysIso,
        syncInputDataset: syncInputDataset,
        initAll: initAll
    };
})(typeof window !== 'undefined' ? window : globalThis);
