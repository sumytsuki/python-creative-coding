"""SIGNAL / 009 — a Pygame study in halftone, distance and contact."""
import base64
import math
import random
import zlib

import pygame

W, H = 1080, 1120
ART_W, ART_H = 1672, 940
ART_SIZE = (1080, 607)
PERIOD = 15
TAU = math.tau
INK = (231, 231, 223)
MINT = (147, 239, 201)
# Quantized tonal grid from the approved concept. Each value selects a glyph.
STENCIL = (
    'c-rk<i(=e32s9wc|NqCQ8PLP~Xg7_w*`B3tlO}1>J7HiLUfZ_LI_s>n&N}O?v(7r}th3HKpL~R`bv|EA+mh73B&&6nFxL69C'
    '(=!p$Uay+;u3Np>AIGW19B4LQT$%l@~M)7kf2Hn*?p`o;YE`tOG2N9=o~31{ZW0Fbg9v&$VP_tKs<tDo0=3|^7$}n@fT16RH'
    '?p9v*|(&A0{Sxp%55MUa}P<eS!y)(4l75=#fmNzOtpXWb_e2a^>lO!C%!SRa;k<j6OhzbW$c~7Zh*R>M1Fgg&ICIf|aU9syP'
    '+Qwl3v!#Z>hul~OJwBS~LA_BI(jwSEyCQABFh(v`fh_m8WL-UUf8bgG&(RXxi4Yfs9uh-V&cZ&hy0Ta!=)4OK{H71WhI=Y<('
    'Q0^yCE1niswF&KoD(q7Ho64D1q=ngM<bW~-O(+-!kr1W!|(_GNO)K&4+=%^wFsUpgI+4qu`lzv2Iwg%)h6bDWSZ_G3$yv-T7'
    '4no?i$y)&L?{Equeb<N|GN++C^%&`el&#eGH9<I(ke~9laA2K>QfoyE!6`WTL$vMY&81Rt9p4UVRpnawioYZ!>F@whTdH_+R'
    'h>c^B{-s@^`j~h2&QUOo>U47wH(yh)J}i7P#V4M5F7rdx}N%`2Ch|DmJq^LSZ4_zz%5a9d9r(Z$xBQp3df;AlgkFww$+!J<f'
    'Iv*sqd>?_ywykrjJs1r(9nZK0whbf+)iT?)x%%-}X2XT#sq5B$3TFFI9lHRBVu|p|kFiwjdb-<RQ^#R4F(r+hO~Pd#3ENT3O'
    'mty-&AtB(xzSV!05dOg?IJz5$l73AD;H(Pd@&r5wVle^|GBMkv$~oJ*)0wD$2Pb4)u4YlO5eTK`U!Oo&(AQ$r9dYWkC-H|#;'
    'PU&z@>qQ`OT*0FatialnM7Bj(t!BWySDe|%~a~1PB+{0NB)1Mi({`^BcxM;8k)nM_yy@YP`M97VFL#k6{!(dsfflIq)t-{&^'
    'KP+1Ot2!hB7F4EN)&O!kBs3QSiOWYD2ceVx$&ipBfZ74@R4djffgZ}b_OD7v?yQ_PU=V2F_cbJP@J?If!9jxOWJ~~>Q+b4T>'
    '*l{663yOTCx;_XQN=HTNBp=71gk(2l?;JyV;=Il^_O)>sU*%Fc(pcyR0Vw2ZPKJ>%%*~^TOP0T5mZg+qiulRc?aCsQdOyxbE'
    'EVYuzOuXdMhDiJk%;0yNhzmbqlp0t5GwWfP~f1nFA4UM-|)cG<K`D>&p`I_pUjc-f`Ol)*Uo!<Sg!(B#Klul?oPGAe^!gG7v'
    'SaLe`g{_8f!i9I=kB$tYEj=Zf>xD^ZQIYOB?+*3K%hYc%+ZVqexF3A(K@ZiCwn^>Th^WL|qqa^rxWkx2Xrw4Cv=N!nBCDW#='
    'Izd9BTcO(OX&aStaYbaB3m?S*$Xd!}^uMR~TMb~{)#|9mdAI+T$7zAwiu%Kfr3g1hU(Xw{Gl#utJkfIh(EocH~vw>59kURqf'
    'tX$uN8Z}<H&HA@ZI`vSE*cKbakZd5rvoShKO_P?ndmgdgSUHi*K32%AUTH>_PC>3!f07CcPc^Gksw0-#j@?HO3E5+6odN8j)'
    '}btL_gq2~r1pv)CRLf3E2)a5KJUzXgCxKobCp}Qd9Z!I!4J*$O{_%##AK102x}Lrv<%+8l^fMo42eWirhJkMBmpf~6)Ij5%*'
    'up%w=hyUS1Fq4k^H__Bk3JVa6+!Ns4-4dqdc<ae78FOrbGHVk;x7}1Vn(+UoBa8wZa4|<IIe-T!D+<nMO^!?x;;jlv6Ny4jv'
    'pi%=hewy}oBc(DNGgA*fP66rq&*qe<Q670)&uVyh|>I(TI!vLOlBwLRhfG9PZ3qeL@AJ2Z?@&s?-*#TX1UD^#n206OHq=ozR'
    'geMpKH6m<=-b}UMXYOi7!M-ZJ$5bsw-Z3xr{0-0PyRKiVMn%=<xl5?uFmAfOwg9ze3M30Ag0M*$kR5PRYq^VM(ZhByQ>8O@E'
    'q`g0gc^oKEy&<Hpp+40Gp=ZdB&Ov^~QnV_DN8nq4wzKk|9hG<nI|>_Ga(7GS^?2#pX+KIRv0NVI9~Bf->0}xie}U)Rzgk2}V'
    'vn+Sh<H#S+SU3T(6mNP7l8_low?$a5|*{_gZkfbSrL&X@WMnz#czFN72b!Hr1anHZuojJ6^1bw@!=dVg@iT~;AO_aDJmg=?v'
    'XW5?g0zK*|djz>bWkKb5@7O4JD;J8yf0w-Ql^v5uF%uxXKOcZnR%QfR!-tBsuQ{DCsN)wM%MP45bRUv|lwZ%X9!P3x*|^eF6'
    's#cfaAJ6a3oa??>Y@0DM&?5$$P=7C5&+8kNYcZvU!vLK!1r40?nox+L3KOfaI6Z%9ZIo5AK<JMH-lC`@rRqQ7e7Qv}fd#(QD'
    '-^iWJ!MBao@sJAZR1K@-_204L#0XcCykh4`20dbSC$TWumDV<qu)m_H1PX<z>b(3ALa<xh(k;*CTJ1NeLoi>TK3P3x}AW^~<'
    '-F!k42}mGA*M@}rJ^m&u_oYJf#L)SY{A$%2P@{|vt9)=zXa0B?x=n8aquzJPLLl-;NNBWv^GNYFHn$b;V<bvT&0Z;lt&b<ko'
    'WyQa3w(E?h>F@X&KpIkP9tQLJ>svmBoX+HseV%WU(bzoxQt8Ey&4<x*r{2MbG0ZH^}I%7A{vVajnO0}9+1K$qD8r$V5Y_>UC'
    '~f5P!GMo`6AhKt6+|idmDFpJ{HMzY)6XD4H=1y$g$>%>a>uKU~`N15s?xCrtDD71$1{E#?E$Q=riE(8{ndPVq%CW?ppv5S`1'
    'd*k!5HwyO~|Zw7~~2F6Vb({uA(Kj+Dj!9o!}4W8Mso&>JofYQGV-0*{;5{nW<<b*=ye{x@5F5&HqBqOpYZB4W0k$f5k-bx6-'
    'b*1t5R4-IIHf8-1rIR8}90Q6^albkC}$;q6MGN1icyov1pjkc}znY=gZQj0jJck=nnIzW^yBvev$O+}7qPf6)!SjtF2MGBn_'
    '>7J@sRYE5~#@slAL&qfs<J*>zcwiy-_Mq8SoZL{<7tvTw6p}Jmu{!%siHo{3I@E0SxirRF?q@_38=1AjJ<&r=5%Nq#8cRfHS'
    'UQwJ=uO>YD?X`TBt80M0u(JA3iL7R#8s(f-OUTSmWa+!BlNS%v1Y4nnt)qjUiGen!igXL$s1dCV-alANRlG^Y8gAv)_K-jSV'
    '=O1Qf5Eg&>cc1fCchDkPx#)8R(i&p%8<!G^s2RooDNe^>WCAZykaMjfyhih(M!QzqR{$XA2kw0)zNAD3T8`<~J@8oo4JREW^'
    'GJz59Ij_(uB>=@zH<bfPy|Hd(~V5JAx$@WQH8JyS>tHLBa81qqcT%y~n<z@lyqSvN^YSTySzNj*cpHm!LYZ(y8MM_H=#q83G'
    'rg##TXQ0*w2sXQ3E7B(SjC9+em0AC_HIgVw$)?luYjsQ+0Q4k5BP$COh!McSB7jPyQ!JxByi(WX}-odu1OdJEMUY&2VLquf0'
    'S*!v<wqJ~|qT0{3h~tBnh~A+}6Di6PtenctR187cR@1ve9$}7~sBbRVh3MXd!DaMDL?(6b@vC#J$YF{1SF)_+_yfE~pCvI1('
    'Y;GXqqX1js8FNH6(#fbJm5Av=n%i^b*vb!u|W5mOdYF?JhLjqY$WQsgb+m)ict~^N^Tq)u>`efiRf*h!6LWdc!6!RBY`UD-J'
    '}H*N^ifzh2$3`p*wJi=xu7$M;5D(i=IWK*&P!Zg!^6yUrNfrXf5A)pEI&PKMjLR(0LiKT8QCD2#FJ@^61-rFnBr4-SR;WIR='
    '5Fz5!+F($Bj0FQ9HsHby#SZ~fc7?mjUh<;7y<#A8^^hS)HM6b^}o(gsVTdoA(9)=p8@7_~3>A+R@2S3AMu>_NR$$Khyg@@BI'
    'meR}s}rbI1946sa<L)z0$kjNI@Xqk=Pmt_`TQXsOWDO%0Z?3#@2cO>Xw<mw;!MN~n)7Mh~XFBXbq^Y&(!JStZ)w__(kv8L9%'
    'BB0<!@thM=qf5o%+>TAXo&o~Py#>MjN|~IJ5%Qs}QTWOq?JNC^z16IG&1-7S?@XNMvk?OoPfSF+1G#QAgaI5R@ZpXW(rbl`8'
    'qD`Jx9~86#T(H%HzGRF*VLLPC=LSJv$?HNX9()&FatUP;3>!gLT#qdJKyjMKD6VuicR|f2nYkSQIyjgN@<IfDx|Pw^lpqCI*'
    ')tW2en(ia}VwN8__}a9E5AanDq-8Rp9_OA11}2D|&#~5g~)^vp(db&ly^BYEL>x1<Z3!7_fp2%?xL(B^;Q_Q-H9qmDG2kFi*'
    '%Cd2Ki-g~T11mU}lQ2Nf(VK1DKimmd}7N<?>2pb^?LuMQQy)%4(n#n7&9_1L(SD5lYWUM|=<`xGlYefGuIhwc4t^C1)dJ>~7'
    'aGrbwzCrh*)S7oWuZy$ERtunTeQ=?u-3a<e2(LL+zAlw$G9Kz-?uw5|xmohSz-KWX3=QGF1XjB>>o(j}UpaDBI6uxBi9ONk-'
    'L!Lf!c4L=sUKDA_A#fygDW|bIX$49Txgb%WcX5cEN;$h^BuEB}Hl+xhd|FrEkGa^phh7LaF6BdPtFum>2`H0U?@?lCtF3FcK'
    '|B51Cgk(EAR)<l_#`CsmOLs8|9cl%@(nO-eBM)=<FLT@;R!-{ePQD6@K|YnOQxH=6KCQP)g=;nq*hTLHn@hrGRHxG9fW+0jj'
    'OkX-L6NmiImfI2u*<1oS|u!BiDpe24dl<&$P}H8)SdMe*6Oh+PpaK23HH&wQ?qu^I4Rf63H$!my!6?sFY&L28hEkm-lZdlAb'
    '*v<_!|U6MT!>Fmy9pIZZqqEX4Lpl7X!aQ<49JA7U*z<JY!Lq%Eg^r)czV^yr^reC$4+Conz%%b_!qYnPGXU`eItHYB#mF_(z'
    'xh{=4GF$b`gNlfK^F_O06@8jY2!~aCp?_22P(`rz=MgCNLHkXI3zRwiyCS%&F#h_^~aF}P1$HX0ZY2W5o6v&~<KOmvE9pszp'
    'D=`t#N8o9jAjDJZ9c4*l{HxEmW(1pOF{RdxCV%=IPRpADBgm;@{|5zxMwXO(FuTmu!gM7$Z8_~Po@DaJ=&Q{!YP&t1eHt@dE'
    '_mQej4Mdh4ogJTdp8@$P+pNuSFmzB1MEuznn#COEY-TKl~Zi-^>&NdkocVaW@appRI9rlI-|n!yRx^1FOvx*cCcs5%wFbqbX'
    'uvlU6WHsAxgF}B&c@)ipQ(UmGhCo<FrA@Atd8iVTh#Mn>+o=q`t9Z-N#XKx^)^8;;(ArQk%vv(s$L*tU+i`;l47=S3?TKv0N'
    'wVQfxWL5|gMw30?csYXybDS7HG!OzssW1dT{h7DwKVOAJ!0!|J>Fpe(2Y_ew7Ha-f`3z_=LwsoovU4O)|MAD7+P4XNc`tF`e'
    ')!I-O$B$10Eh0LkQ{y#5XqGhcw!Uy&jf7@!fd=;v+0o2%Ome}l9ilvz3&dnk$DC=G;%e_C++o(s{;CcQCA3~01wTz#7Q7c!t'
    'z|Gyc;eX#UnQOMK;OZ^4Qg5@iDtO*NR=){LX|c@2(@C*S+ZXjj^I&#GvQ2KMjX!{T!gZ=S*89|78ZW(~gpiC&UQo)J8d^x_B'
    '<^<OegmJe);87mnJEGL)ZsbkTQQg4yp0y0%_R*W5%rV4Rd`;Z?n^MR*A4^eCDuV=EmJn%<;ks)mqXjh3rW4puikdIZrl-)Sw'
    '{K1=}V@4nH;t{&z$UgW)-6fOKz|MEircMm6&u#-l-}YmO60nAXhI{&xS>wQ5JnU31xTg-dj;`xA}~+D|^GnO-_q|9|f1&&8*'
    '3z{|B+#Ygfl^Ki`fTwRjD*bE#1AZkbZJPOa&t>+!WTh!Zh<e>3ts>MjGmM<^a`<D;9EliMw`(&u(*U${LfSS(rR%DTP*q2!p'
    'e@3pKR^8yo6jIsIxYksgkAlzJAk9#p4B0g5nZSzw1YFZTNi6!D=JCb@qGN1qp7j8*R+2-AGM-(s*H7q$?QWFmYr%)TudgP+a'
    'Z*U_n2Ne);h$rJO#`<upUN(+wh|id(z1zeL?=_+qh@0nNZ=2SP9b|Ni()uP%kDyp4)JwUT>0kzfii;QGVDPu%v#whMO}BE}w'
    'In1|A)5@-Rv5eEDt%>`$FGS5UEeXQ(^~D<xlr6R^fQL5gh#?A$Q_uCqxw0KfbmxR{IR=xY>c@QU0R~0SSIN0;ZL+ec&EkgSk'
    'HPQkJD)8S=7IbZnkl`D97Zs=AlM~>kw?OKu%PfKik^yW9f^#uP7m_S41@3XL91se8Osixp6ZE)|+{7U;W0IrFs<*MK*Qt1zy'
    '<X&P6rU%|SS*O-a@^mU5dqf>M;H1WTLT?=<A0ZO559=Wrn_hp3|%uWneqsvL6I>Z3bAw-3pn<k<eqZQN~&w0BCxUYAK>Zgk5'
    'R`5D)ja+6=w=yMTd^2#rAf=3Cp1#|L`RFa(Og{lKcyxI{Qp~&Dk1m81z&cz6YrRtRo4(gm{HS0?#<e7vz&A>e(*~UU`U~Do>'
    'tezap?%S@-fjTZ_<B&Yyy|$oK0(;MwtGGIf5KQKXK~t<#^d|K!TEZH9(1-qF5J40xMmlgEag0atoz6_s=~!AK2ae(f%>Un2s'
    'KhKEoftY#66l1-ee4OR5Fecw{C(IvZ?N6SM$_HvF{Ztd5No_>BAqjz`2~P|vg@j2Iiob%`&xWY8!CK&37N?lnL=7rF=Bkfqi'
    'RKrs{yL>73LfcWz5Pp)e3dgVdzww4rxqAA>JltDA?!>nU^FrO7ksCuAlPnR5YHKba10TYI(uD#D>vXg*;x;=Qo29Ch+sgrxb'
    'hBQM=g=lqZtTmBYFswH4pKp|NUGb$8N=j<j#xcHvwIZF4QiWVyuiHwOW2yG!URw*m*lGH)Fr&1~oz_Vyiq<^fWTSc`YaGAE@'
    'LiHuDSanQw(0;`+m;0P|k4w(jgF6oy?&S5NvrkM`719g4#7=o*fQ=q)z94u6!S34w|wtuGg;f>)d6A}3!3`gI8LWN1`nzY?b'
    'JZbT(BL*z1Xtny>xy@n-u<PAgYQ(8}Z3zL%0Y1!lys$*;kG!+8zS}SNQMQ6gLRW<LiYiYqrdXqm>;rf@BtW!-4vEyzl_xnc@'
    '13XR5{QM;H!elM8>KdJ>$Xxd=pcU8NGMV1fZnm~oa_?-JYMLySUR+EPrcd9_kd3L#+B4dFDk$J2~Oq(`PPVSFn+1DqMvOYS~'
    '*ZKc<2v=Pu6c;P>pxAjo;sHR>_5n@=YX4#!kI>5x<ZmO4x}SCeozwbJtZN&~$QeIw@-0z6I)Yl-S++qixPf_{h*PNl2m?k6G'
    '`T@VRn#N}&cFYzio!?+<rQq+4IAa=Rm2-3o4N(349D4rAsHFr-0G7{9INaN%}mruMh3P(@{%$XDHTus(z9zOI$yM6CG&Ql!F'
    '9h>Z(K>z3}*J4-dKWgfpfhcI?*%B8VfO6i8a1|@oe3Q0)YOnTw!p$Kmq#q?dXdW)A=lMgE5$_CHuMjGaMxszx>ZphYWb&too'
    'u4i(-HtX|{xI5`SVyS$JQL5VmD>uW0xy|erM#z%UTSV>GjY4qJ)|=iHo6Nnd9`@KQs@U8ZPHCO@IXh#4ual`u9X{>|-I3UL1'
    '|uw?zF9&XqAH@_8HKUVo5keKV4~CfigoRuX6ke|4Vt0FII?u;!_ZxnBHRqaknIuKAWJYm7HmBXc}7J-e0=Ss!w(v}sZ?YVN@'
    'wKsX0+*2qn{EI+Zmo4GHnAE*7*Tc=aZduOagdJN65knKdVX78zq(iK3ADu5Y7S%KS(sl);AtK7u8a*&u~ji4xbtwZQFKe`(C'
    'p8WTUri+J{T%IMZYi3Lj?cbZ!;0C7{n$qh;kjTa#poX`OY}xq>^=g}VQlXm*`-)>&trb=FyDopsh(XPtFE|NIAo^oJn'
)


def smooth(a, b, t):
    q = max(0., min(1., (t - a) / (b - a)))
    return q * q * (3 - 2 * q)


class Scene:
    def __init__(self):
        self.canvas = pygame.Surface((W, H)).convert()
        self.art = pygame.Surface((ART_W, ART_H)).convert()
        self.scaled_art = pygame.Surface(ART_SIZE).convert()
        micro = pygame.font.SysFont('consolas,couriernew,monospace', 8, bold=True)
        self.font = pygame.font.SysFont('consolas,couriernew,monospace', 18)
        atlas = [micro.render(char, True, tuple(round(v * gain) for v in INK)).convert_alpha()
                 for char, gain in zip(".:;+*#@", (.51, .65, .78, .87, .94, 1, 1))]
        self.hands = [pygame.Surface((width, ART_H), pygame.SRCALPHA).convert_alpha()
                      for width in (876, ART_W - 876)]
        values = zlib.decompress(base64.b85decode(STENCIL))
        for index, level in enumerate(values):
            if not level:
                continue
            y, x = divmod(index, ART_W // 4)
            x, y = x * 4, y * 5
            if 125 <= y <= 140 and x >= 1100:
                continue
            side = int(x >= 876)
            local = x - 876 if side else x
            self.hands[side].blit(atlas[level - 1], (local, y - 3))
        self.title = self.font.render('SIGNAL / 009', True, (148, 153, 150))
        self.credit = self.font.render('PYTHONWSUMY / CREATIVE CODING', True, (89, 99, 100))
        self.signature = self.font.render('@pythonwsumy', True, (89, 99, 100))
        self.signal = self.font.render('+', True, MINT)
        self.particle = micro.render('.', True, MINT)
        self.show_branding = True
        self.show_glow = True
        rng = random.Random(9)
        self.seeds = [rng.random() for _ in range(115)]
        self.halo = pygame.Surface((98, 98)).convert()
        for y in range(98):
            for x in range(98):
                d = math.exp(-((x - 49) ** 2 + (y - 49) ** 2) / 234)
                self.halo.set_at((x, y), (round(9*d), round(36*d), round(26*d)))

    def frame(self, phase):
        color = (103, 110, 108)
        for a, b in (((367, 134), (1344, 134)), ((1370, 159), (1370, 514)),
                     ((366, 135), (366, 177)), ((366, 343), (366, 731)),
                     ((388, 758), (956, 758))):
            pygame.draw.aaline(self.art, color, a, b)
        for x, y in ((1370, 134), (366, 758)):
            pygame.draw.line(self.art, color, (x - 15, y), (x + 15, y))
            pygame.draw.line(self.art, color, (x, y - 15), (x, y + 15))
        q = (phase / TAU + .16) % 1
        x = 400 + round(908 * q)
        pygame.draw.line(self.art, (116, 163, 145), (x, 134), (x + 10, 134))
        if self.show_branding:
            self.art.blit(self.title, (365, 104))

    def render(self, t):
        t %= PERIOD
        self.art.fill((0, 0, 0))
        phase = TAU * t / PERIOD
        self.frame(phase)
        close = smooth(2.5, 7.35, t) * (1 - smooth(9.6, 13.4, t))
        opacity = 1 - smooth(11.85, 14.82, t)
        for side, hand in enumerate(self.hands):
            progress = smooth(.35 + side * .36, 5.1 + side * .29, t)
            reveal = round(hand.get_width() * progress)
            if not reveal:
                continue
            direction = 1 if side else -1
            shift = round(direction * (112 * (1 - close)))
            dy = round(direction * (12 * (1 - close) + 2 * math.sin(phase * 2)))
            origin = 876 if side else 0
            edge = hand.get_width() - reveal if side else reveal
            hand.set_alpha(round(255 * opacity))
            for y in range(0, ART_H, 5):
                ripple = round(12 * math.sin(y * .19 + phase * 7) * (1 - progress))
                boundary = max(0, min(hand.get_width(), edge + ripple))
                start, width = (boundary, hand.get_width() - boundary) if side else (0, boundary)
                if width:
                    self.art.blit(hand, (origin + shift + start, y + dy), (start, y, width, 5))

        pulse = smooth(7.03, 7.68, t) * (1 - smooth(8.98, 10.1, t))
        if pulse > .01:
            focus = (874, 475)
            self.signal.set_alpha(round(255 * pulse * (.87 + .13 * math.sin(phase * 7))))
            if self.show_glow:
                self.halo.set_alpha(round(255 * pulse))
                self.art.blit(self.halo, (focus[0] - 49, focus[1] - 49),
                                 special_flags=pygame.BLEND_RGB_ADD)
            self.art.blit(self.signal, (focus[0] - 5, focus[1] - 11))
            for i, seed in enumerate(self.seeds):
                age = (t - 7.2 - seed * 1.25) / 1.68
                if 0 < age < 1:
                    angle = i * 2.39996
                    r = (10 + 91 * seed) * age
                    self.particle.set_alpha(round(181 * pulse * math.sin(age * math.pi)))
                    self.art.blit(self.particle, (round(focus[0] + r * math.cos(angle)),
                                                    round(focus[1] + r * .64 * math.sin(angle))))
        self.canvas.fill((0, 0, 0))
        pygame.transform.smoothscale(self.art, ART_SIZE, self.scaled_art)
        self.canvas.blit(self.scaled_art, (0, (H - ART_SIZE[1]) // 2))
        if self.show_branding:
            self.canvas.blit(self.credit, (42, 37))
            self.canvas.blit(self.signature, (W - 42 - self.signature.get_width(), H - 54))
        return self.canvas


def main():
    pygame.init()
    try:
        info = pygame.display.Info()
        scale = min(1.0, max(0.1, (info.current_h - 100) / H), max(0.1, (info.current_w - 60) / W))
        size = (int(W * scale), int(H * scale))
        screen = pygame.display.set_mode(size)
        pygame.display.set_caption("SIGNAL / 009")
        scene = Scene()
        clock = pygame.time.Clock()
        t, paused = 0.0, False
        running = True
        while running:
            dt = clock.tick(30) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_h:
                        scene.show_branding = not scene.show_branding
                    elif event.key == pygame.K_g:
                        scene.show_glow = not scene.show_glow
            if not running:
                break
            if not paused:
                t = (t + dt) % PERIOD
            frame = scene.render(t)
            screen.blit(pygame.transform.smoothscale(frame, size) if size != (W, H) else frame, (0, 0))
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == '__main__':
    main()
