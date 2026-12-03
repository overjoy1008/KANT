#!/usr/bin/env bash
set -e

# ROS 2 Jazzy / shared turtlesim. Never reset or clear the shared canvas.
# Team 4 raster drawing for the 1000×1000 turtlesim build.
source /opt/ros/jazzy/setup.bash
python3 - "$@" <<'PYTHON'
import argparse
from base64 import b85decode
from itertools import groupby
import zlib
import sys
import time
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_EXCEPTION

import rclpy
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from turtlesim.msg import Pose
from turtlesim.srv import Kill, SetPen, Spawn, TeleportAbsolute

WIDTH, HEIGHT = 126, 161
PIXELS_PER_UNIT = 45
TILE = 2
DATA = (
    'c-rlp>u+Q0TG$=Ow<NyCacs}B9oysBj^q11Ud~F^vK`0HbuxQ0nK`~BzKzFD#<R1xlgY(7rKqLQih}4tKoL4U1zL_yTLgttB#>yi'
    '6hS{g5h@fAI%@l&QvZiO&%5lzlf8F)_{5h!lh{dSYku!@f8O_9+5h8zfA_op>#x82KmY14{`;SQ_b>nWum9^G{`p`2$$$B8fAm*>'
    '`Uijcr@!|XfAV{O@khV&XMg;k{_Kzb<A46+-~H1+{H;Iv{onZAKlt6>|NUS4?ce#$Km6@q{_WrVcfa-P-~9Fe@azBnH-Gh4e&gSM'
    '`?tRJOTYHZzxu1+`p&QXtAF!L-}$v){KvoWi{Jhi|N38k`#V4POW*#n@BHjf{=z@|;eY;}pa0e`eCwM(|E+KS>`(sm&;87g|NKw<'
    ')Hna>H@^83Kl{@^`mLY(p>O>3Pk!U4e&lDq@q_>58$bLLKl=B7>>qvK5B~U%{=kp?@DKdMAGrIWfAIZ(@9%v7*FV4bzPrEsY3=jR'
    'dpB=OpH}wUy>6{>+%7*qD!n}Ur10|j;q(2<!LygocFH@?c6WB4?Qd6hi?0th(|eoT&erSgVtJ?dYP<MqXY=)TVQZ`Ks<8QLYx8As'
    '^JM{E^GAjJVX;`)+}zD>X7_T5LWa#`it8-RrBkUCy%I~tLy1r{90-LYLE0PiMFMNlz-k0PR(yd_#J?K$r$c@w>{|`{Vt!x9<M%E3'
    'yh}ch-xFS5^1D1si%W}6r+a#OTJZnnZ&g-SRub`*xH}$?`<&pCcp?}~#N!G0G{;vGwGK*;$h*^br?pb)H7_p@UlMutWwO7&zgcN+'
    'm5b$cGPRP9SSh{L8w@29D>i-HlTHKFW)1p$NDsz=o``##Zk`S+NvtFi&S1K7{_gy|a}M(E-Mh~DS+iCt4dvD0t5>gqemIi-N3wZT'
    '19~czUP&jcX3FUaf=(;(;E--cI$+|#V9*2l2c2H02UdY}P&?sq*WSN7AEJ@o1NuFDB+o~(GbRO;e5qEfrjZ`8n$1r5XA?=ZX>dgM'
    'xK{`r)CUvj-3hV^p1$JaZqClf=x4pN)4vJ5P^i^V_f$H>(}T#4C%j0HgE5?D_yPs!D+$URbmJ<(LW!013irO#`E-ol1Kmr16Z+0k'
    'Ws6uoWZ`vBB0Y{8ulV#<r`ee1C6Ryy#XTNR9Nu6h0B14U#&z#>&T6IC-xD49<TbwqF~`%bBi(~e@b-#TZ#0`hcTf|AVOab!j;kP&'
    'Zg$@B0e4StJ-Ge<O)n4&<P%At2Q6lbB2fp1_gNE3NGLt!bV2+D(+t2_mc=!!tnjv2Nfa;6KI?o$KLh%!@0|{^oqq}Jm6R8BH@khI'
    'P@E)oBEIaQ^k$zAtjw@OIs*n^csP@0duQ*)(IBU%&C=IikE0Ktj|opbAmCBh0Us6eS}2>>8w!Pp-+c++^0L|N0Xvx8L%WZJL1Ed}'
    '`4{MzZ?9ke&FF<Z2ih+|(0MSK6KH!+eAyRrI-#blSSc%1IIr7_-w=Nj)r;>>-#wy#dJ6QHFJFI8^quV?ya39ly;h`y?yvx#&*=-r'
    'lP;?dmJ;-O+)k(2Ou+{QAMj#xx)X1EL-xJX-$Ak?{pCFx<Q@&Rji(>&Y?Fw4(4I}FmaJB!gQMZox9m$MQ$93BeC0vFDnYN?<uqF<'
    '?xu78G5zy%P`w7_{a*Kv6u+nQ)CYP#pHHXl7N9SOfC~bO!?+N_z{k3p7zH{Bc4GbZn@=Cn!SJ<@{r=_jgQM*SwF$kzq=0U9dC=Kl'
    '`verAbSjxjB$CMoXOG}uknH=j&mPmyPiv>85;U1w>F`VG`_B*H<)~J8EL_S3bf;_CXEtO1LQX2R;vvf*&<8qLBU10bdrUt+tMS<m'
    'rT*2I)AwtK`_Ff3rAP35o>{WkoHiHa8Fo1+0Etv$CFQ=ixo3rtvC2RhWG~*FKc+*>onm)wHV?nT^81C_D|p#?tbBf-30kaXsH|3-'
    '4?EaO5a>j0UiTGS9ACX8^b%0!IuAiN()|=ezEo-Ac=3onZ0Lnr3A~>#l^)aCh@H|)l}e>XtJUlEl%BF#Z7#Pr807tKOJI?AW3z`&'
    ')a;+1_a6Jb3G~VlX|b=ql>U4l=@9O<ot;Pgq>ZO5HAJMtca0Wx1!iK!6NL997Nc~#_gU{T{S*_fRBM*LnqFv@wjuHhr7ze%?KbGO'
    '27|$9G=lDW&ApJ~hb^5l#`$qBl)XOfJfedqI<;oyHED7~!$W^L{K)d#XO->!!ch&BA60o247(uM+v@UqeK1COgJze<=C+w_dOb8='
    'w<m7Y$E{|5s0qfaz0)!HIhiYPvS^kt=N<~(z4}AlKiSyY*@uDVXykbU--e7&2lZO5(Q0#hVX%xR-HBu*36q91<Te}i8n6WnI$n&('
    'pl_w!c}zdM?)92LZ$5av^c)AvaeASY%6<*#U#pG6enj74yao;WT8|@z)lG#wUa)h}hMo?B6{J$F2IA3d^LUtc=fUm6f$pZ$0s6St'
    'UzM7Nhp+DG&yntCOW58ZJdVcbfaelsFtXVNBfHH^88v3Do-(@3);K@KC7`}rDI?fNt7ls0*N^De*Bvl?tyUZBZ?)RtnC?hF(8Wr5'
    'aQRVf7<Ui!lv`t@%ua0a!H`$$g+}J`QD&f92_F3rhZ)yqW!vYUe@s8U?sX79X82c!Sa8Sbh3A~yae(wZEOX~0dOqpV>Wvh1a_llL'
    'jn8AX1w#}Ci*bjD_%I%!2_&=a>+{YSz4NXEbcnjs@pOAtd&M`{QL^X1mXzr>^4rj4K>5-G9O)^yUSlu=9VDbThP)n^FQlhJupBRu'
    'B@oY&FO<x_y@378u-Ne%sq0P;bjM0_-`q<;f4)CX-?qpUY$?AD>enij{Py-3J?%6?z}X<MeL*i3@&P^M(@-J36~<`K(vsWda@p;6'
    '_fnF(>3>A;b-?Xl`OfK>*PlbLfAtZ)kk`q@{z|^IQ#gR+*eQ(B3!Kerplr}&K~<M4<o0-c9*>4{Y0a*oIPG>TwBZPMhaK)CdLJ!t'
    'efs)7*-Ni#rE%S%w-z|9T%p|nr(>~gmOiGN&03&?xIH%5#K4=|W28o8P~7GOxYeEH?s`KyDRLk;JiT^!Pk&Xa?T;t>0pvNOnpVi@'
    '7nQTZ!4C9;{5YMZC@l^cZjaY%b%C8dUXPce+%C7<P1fYH!wg_|dXrh8^OhgddpAAuc5nFCrG3b^j~m=}At|3x$n3R^W(jKj>FGFq'
    'n=``}+KMcX$Ley~JZ`TCba&g`ZsKzgnEhNXZz6lwIsceW+}>{<5jyVN4_}?u#!3ysx49*`N~Mys74GQZAYVEiw|t(n8MV;fal&yS'
    '9h7&u!16XkJHh96yA%Ej=-l1AVaDClVY)s&$H|7LKPy$vORx9u=?BlAZ5LR(Oe_+M>=iD31bw!7P#7tWlckf=;?xZDGSI>GPM6cB'
    'H(CuA%4)L#+d^4TTp{l6^s_N~uhU2R+4->40R81rtx|gRK;L=xY(F2-C@oQj%{DhTn}wZxt&|_92PrL-Sg7PqtI_4OnyoGy&@Do#'
    'RAT@zWzb;j)myym?IZg2^%;z`WAwwy#%5_W%>(_DXU|@7bhdu7!7(Z3MJ-#&=PM6%czK?HfripbDW}y&L9sVlQFqEdDV>~@!muIL'
    'qUg1hm$^E{E;HIScX;~er=@%Pev{dRge#FPB+w6^?Qd>yv;z`eB$BZeJ6Fkr-3vpf!)9(jNa>9R*r~WE$SWJpm@Zg?U8&V-lv1f='
    '62~3jQ{L3&$MoKHA9Wv<S#&!Wsl6mUexy4XUMmub#o{TI%--N!4ODqZN5dE5S|#)~D`0I#7X%;XKA2x4H5v@i-=z`|Sb^S??4F)>'
    '`j6@75A^M3Z399ca(-y}XWRR%U9Q%dOeUR5CZgYj+|392cK%tRu%d*29sYUf;zrmyV$|Cxi%Tm7XQR<I8l@7JAT>wczx%9r{cc1j'
    'rLNa`R~yn_?pHRLz50G>tJB;^_#q}cqtivheuqCAi}@|Z7s^PDSDMJt{(gG+&reRmBBUBU)Lo~+=F#Jf3;u?|LrW$;X9A~-ucjX!'
    'Z0IPqwtrA*){uUPgKRz`Gnqt~aw;9Hq0NZ^zs<9^^9TEfX^3e9Wi%iNA`KUzgmBjzNT_S|8XS6THd};g{om-XcWM!pj;Vp}`3hS8'
    '71FahRd`mRP^f0aGO<_`yGm)xg&`iA-u__<;tS>r%rq}<Q!&_J4P?#*&r1xDfmrChY_s!O=jPLgnD6(_K!%4Vg%YElQ_+=th0B-F'
    '?WNLw;e}TgR*Qi?XQzwxOonFLTy1B2L@(@@QcBbv^)q|iZkTVp9xEsfBR1GWZ%`UXn|HSP*_Y7CHsbZ`*ZZ~9oO&*`wSSPR9HH*D'
    '=Y<29YUX7sg)W-yUbWkU!JyG@R30o}I4mW>)n+rM8f>VXQ17AB!sgD%3n7C*En?cI@4ifTq#y2=BGK^NZ0hKcV{6Z!J>P#-I?NwM'
    'REyIpm1A$vE@!jZZqU8azN_W$rEvH%q0!<#&Ix@UhKwbs?Mp6;%QZT%pr8yO9>)4M>?Ll_&rd%cqxVUvdkLD$=NwT-a;w5^R-PZe'
    'd|rCJo#!;B`KdW(P-WR-J-yO)2`0@cZfm4`e*Xw{N4Up|D2OgF0F-<uuQFKy|E1Ma@1G(4zRUEX!Ct>Z__G?Lo>eQ<VS2N|Z5=&7'
    'd<}-r7a}s%v@XYR+>_;a>dA7~Fd>l&BKM}x7hYA88Z0#~uT^g~<1rycBHV_N0D^}$xHxEio{eilzdk=3(R<M50RFPZ$W>}J_&v5&'
    'DQ)3S>JY|9PA8wzWg-G&HNKKeve_!FWf*y+JfeSc@Vpe#nqioSzG^c==))gmTCvkv`O-_~4Ufm`;%?45*XN&JKlq)emr6C7reluz'
    'IkkVQ)`a2a=%DmTKJS&yOviL0DzaDJJFZtbUD#n%i9+`Y|H)C|xyL|swefBS|GEGRO!yHh3{x$Pd@yW!T<ME5=&I*qbXZNZbXd6='
    '47%-Zx1OVuTQJT)J3Kgm?E|ZlPs>#@lS8Mo=+p+4TrQG{rbSET!iZkl-*oGVgKbv)M7`Z$1@JOIPY>UMK^Qs{t<EEQ=j^(9)V#aO'
    'a@lH@t=6+AwXMTvKtBT2Ei$=WKCPaC79*3%#IotBsVUh<^vXfrqUR?Ym>r$qbEngT$~*7bIPCg@`0A~`eb>L~;RdFI`zSJJHJe$s'
    'os6fmE6W@sNaIj>cz9IW-ie45)6+B4C{t5NMiI+Ij!OO+UvHk3N_k3evBE^{c3LU3(TP_u@G(@`i#GQX^TUff`~DOrNis)|=+~R6'
    'Wlx=1UVgHisuo>Lg$&b&uXh-wd<JBCW(L@bndvFnlvoU}Fk%%*gUjb%0^O(|MmLDw<;3aI<8<Q23W>O-aFcP{8}hN2r=5@J&Hk3x'
    'wd~5a8JeLpH0>xh3(pVt^Q9wBD^u{Inx4VeDX;|mNH%TSx~JDl9A(7Fw(%kECbiB(+1v<r^8y2}ha4}YyEw!5hnB|^qh2<|(%fFo'
    'Z}QLT)M`@~+S?)QR(ISoHTD*mW>qsYDuqgoOPGSCC>)!3Shk(t{@UwWg*8AryV0&rkKPO>2D(iHM4~l;<MBZdH(I{x#o2Yg*B{Yg'
    'pxubBtwl|<3IM2P<*@<w*8KAd4fzj0Q6pV3jen__0rStOW)zMsp8iSgRjrcNW30n25(at7N$5eF9*l1rqmvK_2A9~I)BZIX<A?Om'
    'UWEPrr)na=TWb}7UMOuERQNrv02VL}Hc%ja20j&jLI?YlUe{_Vm?@#VdV_8o@iJr=hM31`z@$U|FamwBjZZ?Uzv<rq{nJme;+=k4'
    'iH5^Z2^ut=%bgq?9p<-B{4;Yr9ZZk<&fqIXAn5OZLFjqdgVbsXZ0;_vFXSfnhs?&xMsggFibkOipP`^PSbYzZEb9L0IntrS#Rz>4'
    'NNV+b@x>MxzQz$#;7@=D-dCXJQ#@Vfuk4V~3QJ_otsnZ`W##wqcy<LUClX0=G>$irApoNvye{_U5xq%AqfgaybD-<ooT&kWRlcxg'
    'Q4wnl=@1i;aMM$0dc}-5Frpuonp-f<oB4P*dxAu~Zu~a6vVup1DDmJh`Fx&86GmA~xwB76t2^y6(dZ(uk*;>MEBpKTN@PY&0#1$b'
    '4ph~QjL7sfEJPfx;LSt<2B1=t(-_QTtnxT1Lia*@!2*B>HlTk3)W+~9ds}#8`yE2Z>k+88r`KFG8qf{t;nx0P;Rx)m0L~1|6;SJ-'
    'x?-V)sSYac)Xa=1R^w;d8qkwc(A|oa)kR^1VZp_o<BXu!c_#qZ4Q(HH)XwCaGh%w4es+4Di$=pHgu_%9ZEU~H?>HdTL1zWz7pbyX'
    '-g!Fkr$sc<4|WQ*LZxC;8gaJ>TPR8oduen7DXV;OMImwTc500<=bK%gYQKX)Kh(Y1F9O}c`&|{Q!IZ<y%_&H7!Rr_3P;MF6O@Y&o'
    'PV=ueEE)qDXkj0z(c;!ksl_{K-rQbN_}qA=;3l=$;I?w0_)Tv}?=^enSS-AVs)PP?tyZXo!SF+w9`=|qx=hZMNXS(xd8o5Ev>R}E'
    ')ob*yYnv1bCnZW4a*3P4>ZHg+({;LFrw#d$dQVPF&UoEBojTA1ItX|bp&#XSYSmZM#Z!tb((%kTUt@quPUd0X06Pdh4)YSS0?Oub'
    'd6uBt;#38Zh?{z|21-Nqee34BgFWW_?5xvirNV)L3GF_oW@?pMYI>wPbhj^9UM!y7I6!(SU)rxF^^~5!7~tvr7q|kg$8Cl=Zy1C&'
    '+}%@VrN(Sdx87Xv^s`gY{w*B{1fHre?o@QMa$r}Gs!Hh7Q{sC%kC%z&ibyY%*yok9-2i)+Azf?Gq674}snTlLlvXK)k<W%Znc;M6'
    ')=JHm2zSxDIXflvvv;T0tUny^&ym`~HEXOE8w#Q0NTHi~OgFs%%?r=jbfuQH7!BlbfTu&mWAPz2sAlmF7^fXGKU<qAqfsxV43S8^'
    'eba#nuZJfm&FgFcO^>BTSFG0<NH?I%A>&PI*g6i$GDv!!Za>MFn)zCS*?+^DfR1}-2z=N-gIJ6fGwfiDhGM0%nPqWLbwAd_k6}~q'
    '4l%c2dKj_#xQL6BFzAlTt8}0{jMj3fr(~joQ9?Y;S2-C}8l+E){Iz_ux!Fvxl}gHldo{fgXL#H#*{pa#L{S#Xz_HoQY?fo<u!W}X'
    'MG60H#MOF#eFk)>dZ(RE6Jj1b4~EyVV0pP}hNsWSrsWWISYYL1v5Ke5MbTQJ1Hl>LDs03=cB&&f;4QpRMvejc<|fCjIJFu*zpbLo'
    '8jaN$ax%BLtLgIxc6|m+?+4qfbabnhhEal_CFRIQ)#cM79X&4|(&^gH8CW&WZKb0?$E`BXvNkhRQ>z7n++wj>D30N_U{K!N%mQDd'
    '(W2qakabS8H)XAL&S1Rjb?#uM?q@OV0*iAhU98zm%5a)d$dQgREtiQ@e%d6OM*5V<(Aa|3mgUl0TgfESVY5u3*<qvwybbLRe&<%w'
    ';CD8k-`rYBr_D;Jfo7N6tc7tq?PA|IJJ<bw=MLhoUqjRT0}l0ktkI0fRSMbEv>X-yVK0YJgUy`-b`fa#DX4Vy%~~^$^M5{`G~oe('
    'fozqH;8NU78TfsBb|p~+dX{5ZmfPe~R*h0?^SShHmo*qqA{|=Y^$i+<4G_F(KGkeRWV7M0Lrnr)B$la7(U@N)nwrL#mnp=t%-&|L'
    '2J~8uK|12~6uFEeNkzUl7%eQr7K<F0&Biqe3;{0f)GM_X3Puc9D$?xn^y~gv|N2E3>HbAiwDBf1tyY=Bv8dnSusa<7SXd_$k-&%5'
    'C`69j+DX1y0e99mp?_P*C7=;v985qND2jX!a9cW<-YP=WXX8?LFp)++o1ipG${Pu#k{dTY3_IX=`u#qQp7#TA?;-*Nq)e=s)0uQ2'
    'v(q9m_?}O7g;<wcTR++C9b}7}O%^O@=4lXh7H~V5z(A}3ahQ&$H;Vwzu4tUl=MxMEOJUPijmGTprqZZ5&er{FcyC09c<u(a>@Z4!'
    'zh$JOO(UAGbJJo~W_@-2<fyZG(rC3evTV|V2Z9<s&b1KoW{kjLwNGamps`#wt+A4UE15<<v*M9z^llDzbFhJiT`cTv&aMHEbicoq'
    '0y-b?m~_+A_x%O>&02<D+l4JQm&>&>YwO3YEW@NiHcCq#FM_$A!UzB-7z`mco#o<bq*Fn>l!oy#&2DmOE*;da-0*B5<9vU1*Gdt%'
    'BgajT(fL9*q>JcACU^X1vsqbNUEf_>TU*UFsvzYJ)=fqXr_*YNs54>>coG8i3d3%)dOhwm$du(xvJ8{ms$KLj-){O?Zh(INroqsD'
    'e<0wX8*?Pv$LYwI$waZWx%qh=S8Bch@>(vp3iy*EO1;R0Ae*gNQ7Am9GEz@KXpTv9oK@-KcXuue?C(-c^?mOQhr1r3L(#jqIqNa0'
    'wdi7CG0^bKR1c#C-(zH?yTlwKu}IEUYA36x_%7mid3>>4<w9o2bu;!7EVW2~5_<B4VVp`RLb$PxFc5mR_ZR*1)6@RVbsy60y4Qn>'
    '4{PYB!fW*6qGL6uQ+$yQjn$!Zh~(ngY^BWPc>MYpzE~}%A@D4e1t$sUbxNg?EMVECffZ3!rz=@(wwukH>%0ExXSk{8gV+0Kcus%a'
    'yX!NK)N0J{$k20-=>VT~2qJdTw8&JfGs4*V`r7L1T4Nm+(I^*3d=}<MCr)vAJ)zVu6aAkoYat53=AlS1l1P;sZ!RvN!St?iLr3~d'
    '5AE=#kqbNM)u_Yo(BbZ7TzAo|Nvzz^iDaTkeM>18uOfHt_!um(-YC8p;nOZJxe0@DMz3F94g|;oX7x}Otf5FK!R^&g8W-4Hd!3sb'
    'Qti$<y=Lq7=FLrZZI5w;83u~ZylPB$7~yq}X%VxBHelOs;gm>$mIpkEygI?7393od+-Y}u+(3OASXf+ycRhS)^vg-M+B)7nzJ7Ca'
    '4VH&GbA5e-x;I;`cDLKVTZ_`sMMsp51sponXqblq9(*nn`L7sIU0qBGMIa_neiiZ#matkp;o-=KDh|7Om&b)B$4~O|M5%PL^#-ty'
    'Tc7va{Zsy0=KALS%}w*V!PeWi{r(_JlFku`(P5JcG90ZB-OT}TSECyd%7h^f*&>NBu!b?0TgUi2E^lp}R1sfgZ7y<b;pVwRF)jmp'
    'Zx7(dZ_eMeE>6!nM0qg&&Fx7lyw|?GxwsrOQVuLRPZwj**$fJ-F>+JbAr>t)HzEe1R2Z>O%JHH_0<K?&z(e}#+R2L-#X91v<%A0_'
    'BVEo1wEoF5S8wd19PhUJ{YJabU&BJ3xxTn7M#HgKeQ<Yo`C)LyMIDYsNIa8227L}B;5Ue-=<eIJKq8e+Ou}|WIyoVf2uvjIL4SD7'
    'G_d4=<?B_>3%hlX(>AMr!iU_Deay?7UjL-sLwDm5F(}_nMPt!ay?SwXdwX|#*UqFM>_DDAeF~p=ALPguQ(Sri&=ZrB0{9S2N+hD#'
    'dS-PbdwZaG9qH8+d7RGs#K_Z=S>E47c8~kL*6{^iy!Xgu<i*W^4M)RVmsuO!+}#2G?xvn)Vq^s-N0??ePFme1!K6|u1okAXVM2)4'
    'FO#!t(D8_%?NRwE(pmCYaRQVENf+A>dIP<2(Q6!EoDJ!{i`%O~n`JiYFK9nU*ta(~cY{H<UM+(_Fy6eqXu6dWAsT%`BAEdEq);Fb'
    'NGI*<8MOWS`mo@an?-0j*<@-ZnOxB*p~}`<jR!Q+(e20WPdgX=&re~bd-I|_xH>t>(XnXQ&s+^|FTwsdD0e6~@87;@aVhPj60ia='
    'yhH$+Pv8rLUX&=mhDpDE3=!Xe<rd4S6+AT2E1zV$#~-ng4mIt#-Rrd9^zmx25n;LmCKiFg4)C!J(ES5}e?Ympc>n&*MM5Bv0Biz0'
    'E|g3Ng%iZ|Lg}QG&aDp9ZgqFBj&WBnRvA!!C81v~w%d*4NA$)`>twfm(P~{^ygBRKaFHn8KJiDRIN8B?L+{-V?vQ?qa&vvrYjSA~'
    '00lyc5I&{gd33%2zm~)vl+T^iA>WYBB~bTJz20cF9^)G~ZyK$ut9G4bFQCjoUPq&Q89&f*LlgG<>5cX++WhkUduWFJi>d}WNR)_F'
    '^K-LGDa1U`Cm{0-nH**uX8w8|BL&niZ{l%PvfAyU?v2N$AD}_nnQ&~c-(z5S1<5deo(_|(1LB<9Yh3Vte^X`*c*{vH8DY3sn4g~|'
    'stb@m8O;&pcQNWus;E2uQUN-izddU`(*3yA+QXvL$i(Q{b(YY>;aE6Kwvt2^9XLtTG=oE%MKTF?C#IgAUjUh(n}Xm+5lSS=)eP}G'
    '_<!%7&a6PxU*Yv#z12Q$-|KzcXbj_Ucejy?rZxr~uY8yYs(!x!tTQMoz!TMlb3A=s3?UCO4?mVp(!}&@Ic#;+@{7$Xn4SUC$GcbE'
    'xAiu<p2q{Q0gh<gFC`O=(ln6o@gw@8gO{fcJK&X*c!>|90K)@ZP0}4>PaxD}b2-d;aKL(_T7R)s2RcjWgPV4<e$r~S2yyqg#lJm-'
    'KQlys1)Y>xla5530P{^f55gNBzQ??ma(g7-)*<X0^(I&zEPz2Dhav`291P>WHM03}i?;*_R`@TYFAnRxiN{ay1#WV3N<BLTUyz)G'
    '9FR&WuDplzwd1wb<7Nx0O|@RkCWrJ^w^+ZbpJ1kSAH2`617a`tz0hZ|r$C~Et`KNKC^Z6XIPkraEpBd{;E;n8=5DK7t~P<b$@{(C'
    'ZC^p*ZvlO`-M!Df-Nrqhj(#=WG16V5#l|+ln?ML22Rg23GF8nMH%@TCUCrcRYXNlBeG@V+-iDyRx@&if#Wr|;Ft}<B4G#GB&<UAv'
    '>?`Qu*hqJiNs8SCRYvnqkQNJFMrbK!ah7Y5sE4pSZh+ydFl0cJ34+t1+>kXu>UX={tHzKHC8u$(e2j$NDCHh>50B{c^GX;ih_A83'
    'N<eKez{G?W6vw{W%n{pz@AryBdLj{oFe528xEkDDbx{U<yp3Fs3(0&XeK9c9d~QxBhSny<<}!gkfEC~uR$ldbxp7RiUj;h!*m`jz'
    '5(;@+!#D$@za?-m!^!S2>4@uhbD3RI>mHRG-tTmDe(veKdVUVJ&Z0?)REW+;BS_Kd6I2@E#cp}y<d}5$wOyWG&U(FG*RaSm2Djaj'
    '47%<6$ZPHH=GND8=y{|^hx7;hQ+i(gR41Fk{kwQ}2|TaF&N6}VCJ`DLegl!(s22A~lUvW7l$&KJx17uCv9?H_H*R^WzrT17o*z8a'
    '{dOa_zP_Hx4K4pgx+xr;dpakcB4-C8KP8ZAC$v(D5T9ug>WamU&0@Bi5-6Ga-Yzz|9Msw-IKIr-T~?~yCU9Wh>;4`>a5(Gi=GsVK'
    '&#m#5HaZ3$n%)$1nC4~_<b+ftR>7{q5Rob=xkxP3ZD7Q06tfbcP~fZMc6MzycXEPJS5Dz^C1m(<<LUv8bXW;anD8gFeteuE_}Ey+'
    'jdeLNeISZK$DdK+6L!K_(iCIDVv&yDw`~-)0?0vueJ_Vc2{|5KPEa<B73<63BRJ5(^(VU|-qth6MEPAh9Q~Ld7}5QH6C|C2(7^zX'
    '7|llIjwOj^ql~$>QFRHh<W34=*x=W5jgvCYHxaYVX6?35KGq!M?bX#4<~nb5{xt*J2ErX`zQ{{}L>?+n4iCiQfWuxd&dQhURCWkY'
    '3P`sT3bc5Tv6gFr=8*1Qi_>jww_1blWBe_Cfa=Iy=S{zx0fA~kKM46II;5Kv<nSVF7n!o0NNrEmd9zm;7%<6@BNWhhjFW4Xk-p(^'
    'dcDpzSoy;v)xq*_KU_6-33i=dL=Ng*ES5^eh@cMw0SvpR_=l7m*|b<5H3?0QC?k^lGvyI{f~P~(H$n2Q=GrfCvdjjd*tlR&{{X|)'
    '?MLdv58ncPeN1v0KOgg>pj&h-e$?SjDv>Vc*V&_@BrOu_0KQe+D1+w0(SRqAu3^p*-OC(a1-p@cJGi<Xe5^lsW6;Ws<Bzkrmk5kf'
    'o*bNwrW;c1?GA@R9e`~#7Zb@v3~XCAL36>-?!@y;xS?$TyIf`6PH)hQ@qP($_x2GTe%u~cer<Qqu2(nMR0QLW&-uk+i+6zLftX#5'
    '57>#sv&AKmLgYU|_~gVr98Ispz4S3AT$S+#<3SI}wyUd4SVQ;nApowh>NkeU9~09z>d+3m&1#mVW042NvEV$#drFavTo#A|MLXzj'
    '0H3EO1wt}jjqt)04meopiV1H#5%fZGeIO}!2@4?hZ<CKf8|IFo@+9>#jcT<C0;3Sjfg2fyPGR}QWh~MTm3T@{E+|BX4A2!a^+wq%'
    '5Rx&QAGL|+?HL&BNzmyv&Uie2Mew|}2bX|v*PCrjx>ob5%_rM>j;sP}RK3+|HtY3zv)&-Pk{88|EVn_=iDpzYKnKlDw4-PePfy7?'
    '<2@Ymoj3qZPw0@1aZ00cCa#FzQFovtz7794;IH0R+ucTP%=EiZCaU!&kvd;3F{?KAXw@{{&EXA=$i8OsGh&i__li#n3`XAkLP2yL'
    'ERQEgER(Qlw3ldcUOwDj4#4>JA--ORI+)4ar+lspy{UXMqyzrs1nGORX}q7BnNi5aide>ET7_0WEuIZc@N}r~#v(`dRbT{TCUZ>c'
    '5dIFT$NGV%Ut-)1F0TfVYiQXvn7)3mJa762U|Y>LqU*f!#qvqUF2hqZpo<lbXqcu0QPDI$=wuWSI!t(;YPK92#-Egf=!J%#WjU5v'
    'Nssi#neO%$RDTQDI)*m{K)1C!ZhDvt@ae%;yG7{b>PaT1mf>R$V0H0QrbX*?namuNdzm~YLEWLV!b}UQW+f!@go4;!3%;*%Oct+#'
    'hV;wJ!3UD%5O=qrT@wlbu3;2+__lY_N*g^cUy9AbPz+OXW=SO@*ReAIPo01-8JafX^^C|77U0Q^P@v=xzFD?muYna9_L|Uqs+(Mv'
    '<5+G)?_MGr+6xrjD^&h1xETr|xICB1<aTqp+-{pOE-(9h9;Yi5N~JkYD^t(n1qu2*nldPL{-{MPQq9Pw6&VvAWlTza#cHwq;zhB_'
    '2ynul6iSK^SWxO14ve3@4>>3>=y^22EyR8EJ(#}TT%%*_i|dZeYLt%A8Kv3h)a%VYmnLM?I8<t#Xm(biQmNE(lYLgWw4@b@RBDk{'
    'A(w}=N_;lm*(?_M)F^8vV9pdOCH6=#US&1G6ax!*i21i@^Z|yz2XK9}efhRJNXR4hoNmp)MeUP1M@mV>J#Mcr?vlnMv|p~W2(>zy'
    'S}qaj3{tz)FOcix5=uzv1gWGzBaw0`0}hZRHLG5M2KG4GNqdpglo@F%9#1fA_nv-<Zok6MyUPJsy?a|9M3P@;QmQq}dZVFZ8bzhq'
    'tJLZ>dXF?kTXZ71MxfKFWV2d1v!qD@*P@%1n1mLQ{fd$pBl_Evrkvf_+yM29Wk#TZAzv@iCnHk$hQj~9Lh5oX;UV1tkAZ)C32}GT'
    '8pI=mh((mKtnKcq>D-<Mbhk+3@sM;wE7xf)ltilw$4nt9ZI>7&79lJ}q7y_MmTH2EaN0JfA(zS<ked+oK%dY^CsWDvAT5C&6NE~8'
    'ImRb-o<EHPr(d=QL3e}8892-O?y)esx2L7zA)7L#kt$iameR^8p@WIhOj2l(fk%N3UhpfEQJrN;UuQH;j+ZRjep3Ksp++fXnWWdH'
    'Nd>*ZQ2cV7&g1WHVFkC%Cj6A8ymrR02D-0F4Y_0dtuDPF<g_YNI<-!xv&bzbg;*sOShTVwpc~XO4I?+iHj;^Iok>^S_yCQ~8U)>&'
    'sY#`Fa*|R?+{q-H(n5QM@#158muzXk9<Z%zzP)V@irk=~<)DVhv);Le-H<dZ0nKXtI;}>lmdg#ZDz#c-l^G-!LZ6je1gTU#lJ2rg'
    'SCG|hYz$DKt63$dnbZh1lTu407@@2|uiG6AcJJx@+btG*%>2Ps`?ftuEPcJPnxiu+dN*f^g(%NtD5X_0a=T7s(di5j^9r?4Yf(z%'
    'K$i%WN;xG7(F2WZz)0Jzq@hhN0^viGu3IKGQmsUQSN>LI#BGDI^70WK0)K$`D;%!6gQTmy2Sa^k4Jv-_*iQL836C$Cl2~*SyFsfH'
    '>3}|`lWVnNi^!s~Lncsi`(9G2O&K)ac2ZkJzaxF4UiLuTX(R%7v)qbkg7~1L`~71&&X@qk<byC^wHAX;HwRk~sQAZzD!%OTEVF*O'
    'Nhij;520=jFN5WBg=$`|Q$y94r&M%U9CHYtt|_<;@=LIWEEKnDv6_bRhgql9YNdLw6@PCCHf@0YaBqT3=yRa`6>kMxLi-r1EbOSD'
    ')8%~2%ge4LZP(3V(4p{8-N;q=_*V=XOh9K^U07ULSX_h;`nXlA*ZE`gaycs%;`Y*zEoM_TGkK8v^26=zhi-R_-sSNixCq$Q97B)E'
    '9XFuZ?=2&pj_UZQ`tV6Bc%4<tRqAP(0+yn3_(gPJ;X!gRN|Z^pgK|gVLDGaYTg?XbcneEW;9D}*j_HmS2ZE0LO&jTZnau7n-q`Gg'
    '5YPD4I((v0tivZ+)iN1=+G&FbJm6QD*5>Cy_qoM|`8mMb>ksr06#5CFl&f;?Ass8+Eh@^F9h56D{_Pd1d(iIKHf*VK$9R^tdz=J#'
    'i1v%LfS;YD&;YX#`UahrHAxKGS&hU%8`blQz=AxcRxF5~F3P~^ycDY`GVV;WRnDuY40s9My&B2ogW!sA+_<{EW#Uc3<>|C%*^{Cd'
    'C&9?-S&0RbT_sm3Ri>!KB9gmwT7$q5Q^jJ6g#~3)9Ei=$21K)K^<stRvy<e`fT?m3gOU9D46*NH`Uk{Avwu6N`{GspAfthYSBwV?'
    'AM=Zlj_IaWt4&HBW70|tI=M(Dfkx<<4=l{hFRB7l;RP^)Y;j?|{(@vZh8+%iOg$SUkH8oVIL6)*)89VU9%qfWDPNI4#c84LoM+j`'
    'gu@aHuvsWI_{^7F>ktX07CAmf21&3q8(5gtEvf_J0MeE8!oo4BH&AYsFy{(|Otnbp2A)26O#kqKAF!|9-m)I9{h)hxc{xr8kgiti'
    'Bo45ELMIZ~)k+B^#$T>i${c>A8y1yBcXd=Wzpy|z%6yyGl5vYIS0j4<mz3I<SGT<B$93oDtihl?V3*n9wGAHK<wBlR3UxQk0^I<r'
    '&&lOlxm}Afpw(zJhSjHvXh6KUsEkd`2c}E`$<swt{sk$x20X=(W+DEDzaCXb%I$|ovDdxi`~1}{vz#8gG%ET$G|*Ktxg1Px(ZWn6'
    'vRlM*t;{qfqSWe;d@(Sukn3U#s_243F&AA>f#nz08e4=;;asi36ErRV%VAYC{oRKzL_V2vx`SrimmIsS+w(1Rv9RBS_W>r631i-*'
    'Q|WYCu}Pse>0-1zy0G~4X>?&h6<7!?h8GqTSbGA*^yR7%Pj4wGx=D=|pY+tTP|a`eZpZ0-*+tD^BboHY_wFxEfS$-kqki2i1pBPa'
    'G>cDBW5rR)O=^K$IV%za5DV?X+_2*D?>Q28Wj)@|dVwAx&sHM+lBbU?fb6NSE)hQ{`a;?67(JB<1APu<UZ);D#jV2Pm*Q4qfxzOh'
    '#D4s~Rwr~V(qVT|^=k1kFTH`iy8QsAzh~q1-Y^L+$(eO(nH!@or&;nq^&EMu_(A0J^g6vdUg1BIRdhV&JB-;`sCrf<K4xh!(ruvM'
    'jVjI+9-|<B@PTN5^|qZ_W*_J|PnzcG<7jYyY;BcZrN0UeIkyG2=U{&!FxQLKG9^{w?_e52b)H6)CS?aFT5NB?|IoeL2!)vYgl}-m'
    'EFKvEeRg(CanmZf<&J$NJpkLjN|hE0Cnr)s-_T3(w?L)ZP!*4i?&&<9Se-<`UD_9-`IJLCljQKIetwJ&k>}5V;vipX_=Sbc?q0bb'
    '!i$=0yIkkANS~BQlSQPXtH<aAVh_;$!~2y`oF+%scwyE^WobOEo1c3SwVED1U9kAo^u>kMdfg(FPHM}|dXv*C@po{Q8fSX&{=*ea'
    '@Z>W41If6n+q<jo<?SWzu2`2RL7v8Fz)Oy%m++)Ue*e6*Osu2VV*JtNnCkOikcHeHi^msBn0sjnIm?)wDAsX~8+`ri@WIRQ+X4T@'
    '03viSlB-sA4`hQIlWzBfKTg0g;H%|oa93womT3>}?(XW`@c$q6^}kj5KW9w5V*'
)

BOUNDS = (1.0, 7.0, 1.0, 9.0)
MARGIN = 0.035
SERVICE_TIMEOUT = 5.0


def check_point(point):
    x, y = point
    xmin, xmax, ymin, ymax = BOUNDS
    if not (xmin + MARGIN <= x <= xmax - MARGIN and
            ymin + MARGIN <= y <= ymax - MARGIN):
        raise RuntimeError(f'4팀 안전 범위 위반: {point}')


def validate(parts):
    for rgb, width, strokes in parts:
        if width not in (1, 2) or any(not 0 <= c <= 255 for c in rgb):
            raise RuntimeError('펜 설정 오류')
        for stroke in strokes:
            if len(stroke) < 2:
                raise RuntimeError('경로에는 두 개 이상의 좌표가 필요합니다.')
            for point in stroke:
                check_point(point)


class Artist:
    def __init__(self, name, parts, stop):
        self.name = name
        self.parts = parts
        self.stop = stop
        self.spawned = False
        self.pose = None
        self.pose_seq = 0
        self.node = Node(f'{name}_draw')
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self.kill = None
        self.pen = None

    def wait_service(self, client, timeout=SERVICE_TIMEOUT):
        if not client.wait_for_service(timeout_sec=timeout):
            raise RuntimeError(f'서비스를 찾을 수 없습니다: {client.srv_name}')

    def call(self, client, request):
        future = client.call_async(request)
        self.executor.spin_until_future_complete(future, timeout_sec=SERVICE_TIMEOUT)
        if not future.done() or future.cancelled():
            raise RuntimeError(f'서비스 응답 시간 초과: {client.srv_name}')
        return future.result()

    def on_pose(self, msg):
        self.pose = msg
        self.pose_seq += 1

    def start(self):
        spawn = self.node.create_client(Spawn, '/spawn')
        self.kill = self.node.create_client(Kill, '/kill')
        self.wait_service(spawn)
        self.wait_service(self.kill)
        self.pen = self.node.create_client(SetPen, f'/{self.name}/set_pen')
        # Never take over a turtle that already exists, even if its name
        # matches a name supplied by the user.
        if self.pen.wait_for_service(timeout_sec=0.4):
            raise RuntimeError(f'이미 사용 중인 거북이 이름: {self.name}')
        x, y = self.parts[0][2][0][0]
        result = self.call(spawn, Spawn.Request(
            x=x, y=y, theta=0.0, name=self.name))
        if result.name != self.name:
            raise RuntimeError(f'거북이 생성 실패: {self.name}')
        self.spawned = True
        self.move = self.node.create_client(TeleportAbsolute, f'/{self.name}/teleport_absolute')
        self.wait_service(self.pen)
        self.wait_service(self.move)
        self.subscription = self.node.create_subscription(Pose, f'/{self.name}/pose', self.on_pose, 1)
        self.call(self.pen, SetPen.Request(off=1))

    def check_stop(self):
        if self.stop.is_set() or not rclpy.ok():
            raise RuntimeError(f'작업 중단: {self.name}')

    def go(self, point):
        self.check_stop()
        check_point(point)
        x, y = point
        before = self.pose_seq
        self.call(self.move, TeleportAbsolute.Request(x=x, y=y, theta=0.0))
        deadline = time.monotonic() + SERVICE_TIMEOUT
        # Wait for the simulator to actually report the new pose before
        # lifting/lowering the pen or sending another movement request.
        while True:
            self.check_stop()
            if (self.pose_seq > before and self.pose is not None and
                    abs(self.pose.x - x) < 0.002 and abs(self.pose.y - y) < 0.002):
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError(f'{self.name}: 이동 확인 실패 {point}')
            self.executor.spin_once(timeout_sec=min(0.1, remaining))

    def draw(self):
        lift = SetPen.Request(off=1)
        try:
            print(f'[{self.name}] 그림 시작', flush=True)
            for (r, g, b), width, strokes in self.parts:
                ink = SetPen.Request(r=r, g=g, b=b, width=width, off=0)
                for first, *rest in strokes:
                    self.check_stop()
                    self.call(self.pen, lift)
                    self.go(first)
                    self.call(self.pen, ink)
                    for point in rest:
                        self.go(point)
            self.call(self.pen, lift)
            print(f'[{self.name}] 그림 완료', flush=True)
        except BaseException:
            self.stop.set()
            raise

    def close(self):
        # Only remove a turtle whose successful spawn was confirmed by this
        # process. Never call /reset or /clear.
        try:
            if self.spawned:
                if not rclpy.ok():
                    raise RuntimeError('ROS 연결 종료')
                self.call(self.kill, Kill.Request(name=self.name))
                self.spawned = False
        except Exception as error:
            print(f'[{self.name}] 자동 제거 실패: {error}', file=sys.stderr)
        finally:
            self.executor.remove_node(self.node)
            self.executor.shutdown()
            self.node.destroy_node()


def raster_parts(workers):
    raw = zlib.decompress(b85decode(DATA))
    palette, pixels = raw[:768], raw[768:]
    if len(pixels) != WIDTH * HEIGHT:
        raise RuntimeError('포함된 이미지 데이터의 크기가 올바르지 않습니다.')

    xmin, xmax, ymin, ymax = BOUNDS
    left = (xmin + xmax) / 2 - WIDTH * TILE / (2 * PIXELS_PER_UNIT)
    top = (ymin + ymax) / 2 + HEIGHT * TILE / (2 * PIXELS_PER_UNIT)
    stripes = [{} for _ in range(workers)]
    for row in range(HEIGHT):
        colors = stripes[min(workers - 1, row * workers // HEIGHT)]
        y = top - (row + 0.5) * TILE / PIXELS_PER_UNIT
        start = 0
        for index, same_color in groupby(pixels[row * WIDTH:(row + 1) * WIDTH]):
            end = start + sum(1 for _ in same_color)
            rgb = tuple(palette[index * 3:index * 3 + 3])
            # Short nonzero segments also paint a single tile with the 2 px pen.
            x0 = left + (start * TILE + 0.75) / PIXELS_PER_UNIT
            x1 = left + (end * TILE - 0.75) / PIXELS_PER_UNIT
            colors.setdefault(rgb, []).append([(x0, y), (x1, y)])
            start = end
    return [[(rgb, TILE, lines) for rgb, lines in colors.items()] for colors in stripes]


def main():
    parser = argparse.ArgumentParser(description='팀4 구역에 레제 사진을 도트 타일로 그립니다.')
    parser.add_argument('--workers', type=int, choices=range(1, 7), default=4,
                        help='동시에 그리는 거북이 수 (기본 4)')
    parser.add_argument('--info', action='store_true', help='크기와 작업량만 표시')
    args = parser.parse_args()
    stripes = raster_parts(args.workers)
    for parts in stripes:
        validate(parts)
    runs = sum(len(lines) for parts in stripes for _, _, lines in parts)
    print(f'{WIDTH}×{HEIGHT} 도트, 인접 구간 {runs}개, 거북이 {args.workers}마리', flush=True)
    if args.info:
        return

    stop = threading.Event()
    artists = []
    suffix = uuid.uuid4().hex[:8]
    rclpy.init(args=[])
    try:
        for index, parts in enumerate(stripes, start=1):
            artist = Artist(f'team4_dot_{suffix}_{index}', parts, stop)
            artists.append(artist)
            artist.start()
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            try:
                jobs = [pool.submit(artist.draw) for artist in artists]
                done, pending = wait(jobs, return_when=FIRST_EXCEPTION)
                for job in done | pending:
                    job.result()
            except BaseException:
                stop.set()
                raise
        print('4팀 도트 그림 완료', flush=True)
    finally:
        stop.set()
        for artist in reversed(artists):
            artist.close()
        rclpy.try_shutdown()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except RuntimeError as error:
        sys.exit(str(error))
PYTHON
