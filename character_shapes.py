"""Modular static character meshes, built independently of the VRM costume."""
import math
import numpy as np


def defaults(d):
    # Older saved designs have just one color for all clothing.
    return dict(face='round',eyes='round',hem='long' if d['outfit']=='robe' else 'pants',
                sleeves='long',collar='none',wings='none',skirt=d['coat'],sleeve=d['coat'],
                shoes=d['lining'],wing=d['lining'],head_size='medium',fringe='swept',
                wing_span='medium',waist_bow='none',skirt_shape='flared',trim='braid',
                footwear='high_boots' if d['outfit'] in ('coat','armor','tunic') else 'shoes') | d


def jaw_profile(face):
    jaw,cheek = {'round':(.145,.225),'tapered':(.088,.20),'square':(.174,.222)}[face]
    return [(0,.846,.06,.045,.053),(0,.882,.051,jaw,.117),
            (0,.971,.031,cheek,.188),(0,1.061,.021,.239,.212),
            (0,1.156,.008,.235,.20),(0,1.249,0,.19,.163),
            (0,1.31,0,.11,.1),(0,1.33,0,.01,.01)]


def sculpt(d,loft,ball,band,star):
    def bow(part,mat,x,y,z,r):
        for s in (-1,1):
            ball(part,mat,(x+s*r*.58,y+r*.14,z),(r*.58,r*.42,r*.22),s*.28,n=16)
            loft(part,mat,[(x+s*.6*r,y-r,z,.21*r,.035*r),
                           (x+s*.15*r,y,z,.13*r,.045*r)],n=8)
        ball(part,mat,(x,y,z+.06*r),(.24*r,.25*r,.25*r))

    loft('head','skin',jaw_profile(d['face']),n=48)
    w,h,tilt = {'round':(.054,.061,.03),'almond':(.057,.042,.17),'narrow':(.052,.03,.13)}[d['eyes']]
    for s in (-1,1):
        x=s*.093
        for material,y,z,dx,dy in [('ink',1.05,.218,w,h),('glint',1.047,.225,w*.94,h*.88),
                                    ('iris',1.048,.234,w*.62,h*.85),('ink',1.056,.24,w*.31,h*.58)]:
            ball('head',material,(x,y,z+.004),(dx,dy,.012),s*tilt,face='surface',n=24)
        ball('head','glint',(x-.012,1.05+.37*h,.256),(.009,.009,.004),face='surface')
        ball('head','glint',(x+.01,1.05-.49*h,.249),(.005,.005,.004),face='surface')
        ball('head','ink',(s*.112,1.05+h*.88,.232),(.048,.007,.007),s*(tilt+.06),face='surface')
        ball('head','hair',(x,1.09+h,.225),(.043,.007,.008),-s*.1,face='surface')
        ball('head','skin',(s*.228,1.028,.008),(.036,.049,.03))
        if d['ears']=='cat':
            for material,z,k in [('hair',0,1),('ear',.058,.65)]:
                loft('head',material,[(s*.165,1.24,z,.092*k,.072*k),(s*.203,1.355,z,.056*k,.044*k),
                                      (s*.237,1.39+.072*k,z*.5,.002,.002)])
    ball('head','skin',(0,1.011,.223),(.009,.014,.012))
    ball('head','mouth',(0,.968,.219),(.028,.004,.004))
    hair = d['hair_style']
    if hair!='bald':
        ball('head','hair',(0,1.139,-.056),(.265,.228,.221),n=32)
        for i in range(-3,4):
            if d['fringe']=='parted' and i==0:
                continue
            x = i*.058
            y = 1.12+.047*abs(math.sin(i*1.82)) if hair!='cropped' else 1.184+.027*math.cos(i)
            sweep = -.025
            if d['fringe']=='parted':
                sweep = math.copysign(.059,x)
                y += .035-.019*abs(i)
            elif d['fringe']=='blunt':
                sweep,y = 0,1.14+.007*abs(i)
            z = .245-1.55*x*x
            loft('head','hair',[(x+sweep,y,z,.028 if d['fringe']=='blunt' else .002,.009),(x,y+.045,z-.014,.042,.025),
                                (x*.93,1.262,z*.7,.074,.068),(x*.5,1.347,.04,.065,.052)])
        for s in (-1,1):
            bottom = {'long':.74,'bob':.876,'cropped':1.051}.get(hair,.948)
            loft('head','hair',[(s*.201,bottom,.079,.004,.01),(s*.238,bottom+.068,.052,.054,.096),
                                (s*.221,1.163,.058,.067,.115),(s*.157,1.282,.024,.064,.089)])
            if hair=='braid':
                for i in range(9):
                    r=.046-i*.0026
                    ball('head','hair',(s*(.253+.009*(-1)**i),1.059-.045*i,.071),(r,1.35*r,r),s*.45*(-1)**i)
                bow('head','scarf',s*.251,.707,.11,.048)
        if hair=='bob':
            ball('head','hair',(0,1.076,-.118),(.27,.219,.148),n=28)
    if d['headwear']=='bow':
        bow('head','scarf',0,1.37,-.054,.268)
    if d['headwear']=='bonnet':
        ball('head','coat',(0,1.318,-.025),(.306,.14,.263),n=36)
        loft('head','glint',[(0,1.234,0,.331,.293),(0,1.294,0,.284,.244)],n=72,pleats=18)
        band('head','scarf',0,1.306,0,.305,.018,.264)
        bow('head','scarf',-.222,1.318,.194,.104)
    if d['headwear']=='headband':
        for i in range(-6,7):
            a=i*.205
            ball('head','glint',(.251*math.sin(a),1.108+.253*math.cos(a),.059),
                 (.042,.064,.044),-a,n=12)
    clothes(d,loft,ball,band,bow)
    accessories(d,loft,ball,band,star)


def clothes(d,loft,ball,band,bow):
    outfit,hem = d['outfit'],d['hem']
    ball('neck','skin',(0,.827,0),(.06,.087,.06))
    waist = .14 if outfit in ('armor','coat','suit') else .112
    loft('chest','coat',[(0,.493,0,.143,.096),(0,.61,0,waist,.082),
                         (0,.701,0,.156,.111),(0,.766,0,.173,.097),
                         (0,.81,0,.089,.071)],n=28)
    band('hips','scarf',0,.556,0,.147,.021,.106)
    if d['waist_bow']=='front':
        bow('hips','scarf',0,.552,.137,.083)
    elif d['waist_bow']=='back':
        bow('hips','scarf',0,.554,-.14,.127)
    if outfit=='armor':
        for y,r in [(.612,.149),(.661,.166),(.715,.177)]:
            loft('chest','gold',[(0,y,0,r,.135),(0,y+.048,0,r*.97,.114)])
            band('chest','coat',0,y+.027,0,r+.004,.019,.136)
    if outfit=='coat':
        loft('chest','coat',[(0,.247,-.124,.218,.063),(0,.566,-.095,.154,.049),
                             (0,.761,-.048,.17,.068)])
    if outfit in ('suit','coat','tunic'):
        for s in (-1,1):
            ball('chest','lining',(s*.051,.724,.11),(.025,.09,.012),s*.56)
        for y in (.6,.65,.7):
            ball('chest','gold',(0,y,.116),(.009,.009,.006))
    if d['collar']=='ribbon':
        bow('chest','scarf',0,.775,.137,.084)
    elif d['collar']=='scarf':
        band('chest','scarf',0,.8,0,.145,.038,.114)
        loft('chest','scarf',[(-.087,.566,.134,.038,.009),(-.046,.804,.125,.035,.021)])
    elif d['collar']=='tie':
        loft('chest','scarf',[(0,.628,.123,.003,.003),(0,.657,.126,.033,.006),
                              (0,.773,.12,.014,.009),(0,.804,.096,.026,.012)])
    if hem!='pants':
        low = {'short':.387,'knee':.274,'long':.11}[hem]
        shape = d['skirt_shape']
        r = {'straight':.16,'flared':.202+(.42-low)*.28,'bell':.30+(.36-low)*.16,
             'layered':.278+(.38-low)*.19}[shape]
        folds = 16 if outfit in ('apron','dress') else 8
        layers = 3 if shape=='layered' else 1
        height = (.555-low)/layers
        for i in range(layers):
            base = low+i*height
            a = r-(r-.137)*i/layers
            b = r-(r-.137)*(i+1)/layers
            mid = a*.91+b*.09 if shape=='bell' else (a+b)*.5
            loft('hips','skirt',[(0,base,0,a,.76*a),(0,base+height*.46,0,mid,.76*mid),
                                 (0,base+height*.83,0,(b+mid)/2,.38*(b+mid)),
                                 (0,base+height,0,b,.74*b)],n=96,pleats=folds)
            if d['trim']=='frills' or layers>1:
                loft('hips','glint',[(0,base-.019,0,a*1.062,a*.81),(0,base+.003,0,a*1.013,.77*a),
                                     (0,base+.012,0,a*.945,a*.712)],n=144,pleats=24)
            if d['trim']!='plain':
                trim = 'scarf' if d['trim']=='frills' else 'gold'
                loft('hips',trim,[(0,base+.002,0,a*1.015,.774*a),
                                  (0,base+.012,0,a*1.004,.768*a)],n=96,pleats=folds)
        if outfit=='apron':
            loft('chest','glint',[(0,.553,.081,.103,.026),(0,.717,.094,.09,.031),
                                  (0,.765,.081,.083,.024)])
            loft('hips','glint',[(0,low+.036,r*.655,r*.61,.14*r),
                                 (0,.5,.102,.102,.026),(0,.545,.095,.117,.023)],n=44,pleats=9)
            bow('hips','glint',0,.55,-.126,.118)
    else:
        band('hips','skirt',0,.487,0,.144,.059,.108)
    for side,s in [('left',1),('right',-1)]:
        upper,lower,hand = [side+k for k in ('UpperArm','LowerArm','Hand')]
        sleeve = d['sleeves']
        arm_mat = 'skin' if sleeve in ('bare','detached') else 'sleeve'
        ball(upper,arm_mat,(s*.24,.769,0),(.128,.049,.051))
        if sleeve in ('short','puff','long'):
            r = .087 if sleeve=='puff' else .065
            ball(upper,'sleeve',(s*.216,.769,0),(.099,r,r))
            ball(upper,'gold',(s*.288,.769,0),(.01,r*.79,r*.79))
        if sleeve=='detached':
            # Sleeve rings lie along the arm before it is lowered into its neutral pose.
            for mat,x,length,r in [('sleeve',.41,.115,.074),('scarf',.504,.013,.09),('scarf',.32,.01,.071)]:
                ball(lower,mat,(s*x,.769,0),(length,r,r))
            ball(lower,'sleeve',(s*.478,.769,0),(.06,.088,.088))
        else:
            r = .058 if sleeve=='long' else .043
            ball(lower,'sleeve' if sleeve=='long' else 'skin',(s*.416,.769,0),(.119,r,r))
        ball(hand,'skin',(s*.563,.769,0),(.061,.033,.043))
        ball(hand,'skin',(s*.553,.756,.03),(.035,.021,.025))
        x = s*.076
        leg = 'skirt' if hem=='pants' else 'lining'
        ball(side+'UpperLeg',leg,(x,.376,0),(.065,.154,.071))
        ball(side+'LowerLeg',leg,(x,.185,.003),(.051,.136,.056))
        if d['footwear']!='shoes':
            top = .253 if d['footwear']=='high_boots' else .14
            band(side+'LowerLeg','shoes',x,(top+.066)/2,0,.064,(top-.066)/2,.062)
            band(side+'LowerLeg','gold',x,top-.009,0,.066,.009,.066)
        elif d['trim']=='frills':
            loft(side+'LowerLeg','glint',[(x,.108,0,.068,.068),(x,.134,0,.055,.055)],n=60,pleats=12)
            bow(side+'Foot','scarf',x,.099,.117,.031)
        ball(side+'Foot','shoes',(x,.063,.035),(.065,.055,.112))
        band(side+'Foot','ink',x,.018,.035,.066,.018,.113)


def membrane(side,loft):
    """Closed curved wing with scalloped trailing edge and tapering struts."""
    x = np.array([.075,.214,.378,.542,.692])
    top = np.array([.767,.858,.994,.909,.555])
    bottom = np.array([.684,.466,.414,.456,.532])
    z = np.array([-.076,-.148,-.204,-.226,-.196])
    # Keep the leading edge smooth at the joints; only the trailing edge has cusps.
    slopes = np.gradient(top,x)
    slopes[2] = 0.
    vertices,triangles = [],[]
    steps,rows = 16,10
    for i in range(4*steps+1):
        j = min(3,i//steps)
        u = i/steps-j
        dx = x[j+1]-x[j]
        crest = (1-u)**2*((1+2*u)*top[j]+u*dx*slopes[j]) + u*u*((3-2*u)*top[j+1]-(1-u)*dx*slopes[j+1])
        scallop = math.sin(math.pi*u)
        low = (1-u)*bottom[j]+u*bottom[j+1]+scallop*.087
        xx = side*(x[j]+u*dx)
        zz = (1-u)*z[j]+u*z[j+1]
        if i%steps==0 and i!=4*steps:
            loft('Wings','wing',[(xx,low-.01,zz,.003,.005),(xx,(low+crest)/2,zz,.008,.014),
                                 (xx,crest,zz,.012,.017)],n=10)
        for k in range(rows+1):
            t = k/rows
            y = low+(crest-low)*t
            depth = zz-.033*scallop*math.sin(math.pi*t)
            thickness = .005+.009*t**6
            vertices.extend([(xx,y,depth+thickness),(xx,y,depth-thickness)])
            p = len(vertices)-2
            prev = p-2*(rows+1)
            def quad(a,b,c,d):
                triangles.extend([(a,b,c),(a,c,d)])
            if i and k:
                quad(prev-2,p-2,p,prev)
                quad(prev+1,p+1,p-1,prev-1)
            if i and k==0:
                quad(prev,prev+1,p+1,p)
            if i and k==rows:
                quad(prev,p,p+1,prev+1)
            if k and i==0:
                quad(p-2,p,p+1,p-1)
            if k and i==4*steps:
                quad(p-1,p+1,p,p-2)
    indices = np.array(triangles)
    return np.array(vertices),indices if side>0 else indices[:,::-1]


def accessories(d,loft,ball,band,star):
    for s in (-1,1):
        if d['wings']=='feather':
            ball('Wings','wing',(s*.242,.784,-.158),(.251,.082,.064),s*.42)
            for i in range(10):
                ball('Wings','wing',(s*(.186+.035*i),.608+.037*i,-.165-.004*i),
                     (.056,.16+.01*i,.028),-s*(1.1-.037*i),n=14)
    x,z=-.359,.077
    if d['item']=='broom':
        band('Weapon','lining',x,.726,z,.016,.542,.016)
        loft('Weapon','gold',[(x,.016,z,.098,.069),(x,.208,z,.046,.043),(x,.267,z,.022,.022)],n=32,pleats=10)
        band('Weapon','scarf',x,.204,z,.05,.019,.048)
    elif d['item']=='wand':
        band('Weapon','gold',x,.608,z,.012,.26,.012)
        for i in range(5):
            loft('Weapon','glint',[(x-.12+.049*i,.669-.042*(i%2),z,.016,.005),
                                   (x-.106+.042*i,.834,z,.021,.005)])
        band('Weapon','scarf',x,.834,z,.126,.012,.012)
    elif d['item']=='book':
        for mat,depth in [('coat',-.025),('glint',0),('coat',.025)]:
            loft('Weapon',mat,[(x,.302,z+depth,.143,.023),(x,.518,z+depth,.143,.023)],n=4)
        star('Weapon',x,.415,z+.052,.041)
