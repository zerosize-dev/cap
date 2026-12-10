    # ======================= layout-specialized fast path =======================
    def spec_block():
        K = len(lays)
        sel = b.load(1, PRED)
        with b.block('MISS'):
            b.brif(b.mnot(b.lt(b.add(wi, 3), b.rlen(0))), 'MISS')
            for i in range(K):
                b.emit('blk', 'Block', 'i64x1', a=0, b=0)
                b.scopes.append(f'B{i}')
            b.emit('bt', 'BrTable', 'i64x1', a=sel, b=BTID)
            for i in range(K):
                b.scopes.pop()
                b.emit('end', 'End', 'i64x1', a=0, b=0)
                emit_layout(lays[i])
        # fell out: miss -> general path

    def emit_layout(L):
        I, F, z = L['I'], L['F'], L['z']
        dec = F > 0
        N = I + F
        Ln = I + (1 if dec else 0) + F          # bytes before the terminator
        nwin = (Ln + 1 + 7) // 8
        ws_ = [b.load(0, b.add(wi, j) if j else wi) for j in range(nwin + 1)]
        u = [win(ws_[j], ws_[j + 1]) for j in range(nwin)]

        def seg(lo, n):
            j, r = divmod(lo, 8)
            if r == 0:
                return u[j]
            p1 = b.shr(u[j], 8 * r)
            if lo + n > 8 * (j + 1):
                return b.bor(p1, b.shl(u[j + 1], 8 * (8 - r)))
            return p1

        def bytea(q):
            j, r = divmod(q, 8)
            return b.band(b.shr(u[j], 8 * r), 255) if r else b.band(u[j], 255)

        def lowmask(k):
            return (1 << (8 * k)) - 1

        def raw_stream(a, n):
            # n stream digits starting at stream index a, as raw ASCII in the low bytes (garbage above n bytes)
            if not dec or a + n <= I:
                return seg(a, n)
            if a >= I:
                return seg(a + 1, n)
            k = I - a
            return b.bor(b.band(seg(a, k), lowmask(k)), b.shl(seg(a + k + 1, n - k), 8 * k))

        def flags(y, W):
            if W == 8:
                return b.band(b.bor(b.add(y, X76), y), H)
            m = lowmask(W)
            return b.band(b.bor(b.add(y, X76 & m), y), H & m)

        def cas(y, W):
            if W == 1:
                return y
            if W == 2:
                return b.band(b.shr(b.mul(y, 2561), 8), 0xff)
            if W == 4:
                y3 = b.band(b.shr(b.mul(y, 2561), 8), 0x00ff00ff)
                return b.band(b.shr(b.mul(y3, 6553601), 16), 0xffff)
            y3 = b.band(b.shr(b.mul(y, 2561), 8), 0x00ff00ff00ff00ff)
            y5 = b.band(b.shr(b.mul(y3, 6553601), 16), 0x0000ffff0000ffff)
            return b.shr(b.mul(y5, 42949672960001), 32)

        r = N % 8
        nfull = N // 8
        val = None
        zhead = None
        if r:
            W = 1 if r == 1 else 2 if r == 2 else 4 if r <= 4 else 8
            raw = raw_stream(0, r)
            zz = b.bxor(raw, X30)
            if W != 8:
                zz = b.shl(zz, 8 * (W - r)) if W != r else zz
                zz = b.band(zz, lowmask(W))
            else:
                zz = b.shl(zz, 8 * (8 - r))
            if W == 1:
                b.brif(b.mnot(b.ltu(zz, 10)), 'MISS')
            else:
                b.brif(b.mnot(b.eq(flags(zz, W), 0)), 'MISS')
            val = cas(zz, W)
            zhead = (zz, W)
        for i in range(nfull):
            a = r + 8 * i
            zz = b.bxor(raw_stream(a, 8), X30)
            b.brif(b.mnot(b.eq(flags(zz, 8), 0)), 'MISS')
            c = cas(zz, 8)
            val = c if val is None else b.add(b.mul(val, 100000000), c)
        wv = val
        # --- structure checks ---
        endq = Ln
        tc = bytea(endq)
        b.brif(b.ltu(b.sub(tc, 48), 10), 'MISS')          # terminator must not be a digit
        if dec:
            if z >= 0:
                # byte0 '0', '.', z zeros, then a nonzero digit
                C = 0x30 | (0x2e << 8)
                for q in range(z):
                    C |= 0x30 << (8 * (2 + q))
                nb_ = 2 + z
                b.brif(b.mnot(b.eq(b.band(b.bxor(u[0], C), lowmask(nb_)), 0)), 'MISS')
                b.brif(b.eq(bytea(nb_), 48), 'MISS')
            else:
                dj, dr = divmod(I, 8)
                b.brif(b.mnot(b.eq(bytea(I), 46)), 'MISS')
                b.brif(b.eq(bytea(0), 48), 'MISS')
        else:
            b.brif(b.eq(tc, 46), 'MISS')
            if I >= 2:
                b.brif(b.eq(bytea(0), 48), 'MISS')
            else:
                with b.if_(b.eq(bytea(0), 48)):
                    b.brif(b.eq(neg, 1), 'MISS')
        pe = b.add(G('pd'), Ln)

        def derive_():
            return derive() if LATE else (neg, hdr, t2)

        if not dec:
            ng, hdr_, t2_ = derive_()
            nm = b.sub(0, ng)
            pay = b.sub(b.bxor(wv, nm), nm)
            b.store(2, t2_, hdr_)
            b.store(2, b.add(t2_, 1), pay)
            b.ret(packed(pe, tc))
            return

        def fin(bits):
            ng, hdr_, t2_ = derive_()
            fv = b.bor(bits, b.shl(ng, 63))
            b.store(2, t2_, b.bor(hdr_, 1 << 49))
            b.store(2, b.add(t2_, 1), fv)
            b.ret(packed(pe, tc))

        nsig = N if z < 0 else F - z
        bm = ((nsig - 1) * 217706) >> 16
        cm = (F * 217706) >> 16
        Mx = 53 - bm + cm
        P = float(10 ** F)
        ip = 1.0 / P
        scale = 2.0 ** Mx
        lo_w = 10 ** (nsig - 1)
        hi_w = 10 ** nsig - 1
        sv_lo = (lo_w / 10 ** F) * scale
        sv_hi = (hi_w / 10 ** F) * scale
        provable = (sv_lo >= 2.0 ** 52 + 4) and (sv_hi <= 2.0 ** 58 - 256)

        def extract(v):
            y3 = b.fop('Mul', v, b.fk(scale))
            sv = b.icast(y3)

            def body():
                j = b.emit('j', 'ConstDataLoad', 'i64x1', a=2, b=b.shl(b.shr(sv, 53), 3))
                mf = b.sub(b.shr(sv, j), 1 << 52)
                e1 = b.add(j, 1075 - Mx)
                fin(b.bor(b.shl(e1, 52), mf))
            if provable:
                body()
            else:
                with b.if_(b.ltu(b.sub(sv, 1 << 52), (1 << 58) - (1 << 52))):
                    body()

        clinger = nsig <= 15
        if nsig == 16:
            with b.if_(b.ltu(wv, 1 << 53)):
                extract(b.fop('Div', b.fcast(wv), b.fk(P)))
        elif clinger:
            extract(b.fop('Div', b.fcast(wv), b.fk(P)))
            if provable:
                return
        # double-double (w < 10^18 always here: N <= 18)
        wh = b.fcast(b.band(wv, -128))
        wl = b.fcast(b.band(wv, 127))
        q = b.fop('Mul', wh, b.fk(ip))
        rp = b.fop('Fma', q, b.fk(P), b.fop('Sub', b.fk(0.0), wh))
        dd = b.fop('Mul', b.fop('Sub', wl, rp), b.fk(ip))
        v1 = b.fop('Fma', dd, b.fk(1.0 + 2.0 ** -44), q)
        v2 = b.fop('Fma', dd, b.fk(1.0 - 2.0 ** -44), q)
        with b.if_(b.emit('feq', 'CmpEq', 'maskx1', a=v1, b=v2)):
            extract(v1)
        fin(b.call(3, wv, -F))

