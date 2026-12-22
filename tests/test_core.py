import json, math, tempfile, unittest, zipfile, shutil, subprocess, pathlib
from natura3d.scene import Scene, History, MeshObject, read_obj, write_obj
from natura3d.geometry import PRIMITIVES, transformed
from natura3d.addons import AddonManager

ROOT=pathlib.Path(__file__).resolve().parents[1]

class SceneTest(unittest.TestCase):
    def test_primitives_valid(self):
        for name,func in PRIMITIVES.items():
            v,f=func()
            obj=MeshObject.from_dict({"name":name,"vertices":v,"faces":f})
            self.assertTrue(obj.faces)
    def test_project_round_trip_and_history(self):
        s=Scene();o=s.add("Cube");o.location=[1.,2.,3.]
        h=History();h.checkpoint(s);s.add("Sphere")
        s=h.undo(s);self.assertEqual(len(s.objects),1)
        s=h.redo(s);self.assertEqual(len(s.objects),2)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"scene.n3d";s.save(p);self.assertEqual(Scene.load(p).to_dict(),s.to_dict())
    def test_animation_interpolation(self):
        s=Scene();o=s.add("Cube")
        o.keyframes={"1":{"location":[0,0,0],"rotation":[0,0,0],"scale":[1,1,1]},
                     "11":{"location":[10,2,0],"rotation":[0,0,90],"scale":[2,2,2]}}
        self.assertEqual(o.pose(6)[0],[5,1,0])
        self.assertEqual(o.pose(6)[1],[0,0,45])
    def test_obj_round_trip(self):
        s=Scene();o=s.add("Cube");o.location=[3,2,1]
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"mesh.obj";write_obj(s,p);new=read_obj(p)
            self.assertEqual(len(new.faces),len(o.faces))
            self.assertEqual(new.vertices,o.world_vertices(s.frame))
    def test_invalid_mesh(self):
        for data in ({"vertices":[[0,0,0]],"faces":[[0,1,2]]},{"vertices":[[0,math.inf,0]],"faces":[]}):
            with self.assertRaises(ValueError):MeshObject.from_dict(data)
    def test_transform(self):
        result=transformed([[1,0,0]],[2,0,0],[0,0,90],[2,2,2])[0]
        self.assertAlmostEqual(result[0],2)
        self.assertAlmostEqual(result[1],2)

class AddonTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.manager=AddonManager(self.root/"installed")
    def tearDown(self):self.tmp.cleanup()
    def package(self,name):
        folder=ROOT/"addons"/name;p=self.root/(name+".zip")
        with zipfile.ZipFile(p,"w") as z:
            for filename in ("manifest.json","addon.py"):z.write(folder/filename,filename)
        return p
    def test_lifecycle_terrain(self):
        pkg=self.package("terrain_generator");a=self.manager.install(pkg)
        self.assertNotIn(a.id,self.manager.enabled)
        with self.assertRaises(ValueError):self.manager.execute(a.id,"generate_terrain",{})
        self.manager.enable(a.id);self.assertIn(a.id,AddonManager(self.manager.root).enabled)
        result=self.manager.execute(a.id,"generate_terrain",{"resolution":17,"seed":42})
        self.assertEqual(len(result["objects"][0].vertices),289)
        self.assertEqual(len(result["objects"][0].faces),512)
        second=self.manager.execute(a.id,"generate_terrain",{"resolution":17,"seed":42})
        self.assertEqual(result["objects"][0].vertices,second["objects"][0].vertices)
        self.manager.install(pkg,replace=True);self.assertNotIn(a.id,self.manager.enabled)
        self.manager.uninstall(a.id);self.assertEqual(self.manager.discover(),[])
    def test_character(self):
        a=self.manager.install(self.package("character_blockout"));self.manager.enable(a.id)
        result=self.manager.execute(a.id,"make_character",{"height":4,"build":1})
        self.assertEqual(len(result["objects"]),16)
        self.assertEqual(len({o.id for o in result["objects"]}),16)
    def test_image_relief(self):
        a=self.manager.install(self.package("image_relief"));self.manager.enable(a.id)
        result=self.manager.execute(a.id,"generate_relief",{"reference":[[0,.5],[.75,1]],"depth":2})
        self.assertEqual(len(result["objects"][0].vertices),4)
        self.assertEqual(result["objects"][0].vertices[-1][2],2)
    def test_reject_traversal(self):
        p=self.root/"bad.zip"
        with zipfile.ZipFile(p,"w") as z:z.writestr("../escape.py","")
        with self.assertRaises(ValueError):self.manager.install(p)
        self.assertFalse((self.root/"escape.py").exists())
    def test_install_does_not_execute(self):
        p=self.root/"evil.zip"
        with zipfile.ZipFile(p,"w") as z:
            z.writestr("manifest.json",json.dumps({"id":"test_plugin","name":"Test","version":"0.1","api_version":1,"commands":[{"id":"run_test","label":"Run"}]}))
            z.writestr("addon.py","raise RuntimeError('must not execute at install')")
        a=self.manager.install(p);self.assertNotIn(a.id,self.manager.enabled)
    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg not installed")
    def test_video_trim(self):
        src=self.root/"source.mp4";dest=self.root/"out.mp4"
        command=["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=64x64:r=12:d=2","-c:v","libx264","-pix_fmt","yuv420p",str(src)]
        subprocess.run(command,check=True,capture_output=True)
        plugin=self.manager.install(self.package("video_tools"));self.manager.enable(plugin.id)
        result=self.manager.execute(plugin.id,"trim_video",{"source":str(src),"output":str(dest),"start":0.2,"duration":0.8})
        self.assertTrue(dest.stat().st_size>0);self.assertIn("Exported video",result["message"])

if __name__=="__main__":unittest.main()
