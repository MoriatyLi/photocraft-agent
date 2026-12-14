import concurrent.futures
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from stdio import Rejected
from workspace import Workspace, definitions

CLI = os.getenv("PHOTOCRAFT_CLI")


def data(result):
    return json.loads(result["content"][0]["text"])


def rename(item,req,name):
    return dict(document=item["document"],revision=item["revision"],layer=item["layer"],
                command="layer.renameLayer",params={"name":name},request=req)


class Routing(unittest.TestCase):
    def test_no_implicit_target(self):
        for item in definitions():
            if item["name"]!="list_documents":
                self.assertIn("document",item["inputSchema"]["required"])


@unittest.skipUnless(CLI,"requires PhotoCraft")
class Recovery(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root/"desk"
        images = [root/"one.png",root/"two.png"]
        for color,path in zip(("red","blue"),images):
            Image.new("RGB",(80,60),color).save(path)
        self.start(images)

    def start(self,images=()):
        self.w = Workspace(CLI,self.path,images)
        self.addCleanup(self.w.close)
        self.docs = data(self.w.call("list_documents",{}))

    def info(self,i):
        return data(self.w.call("inspect_document",dict(document=self.docs[i]["document"])))

    def test_lease_concurrency_rebind_and_duplicate(self):
        with self.assertRaises(sqlite3.OperationalError):
            Workspace(CLI,self.path)
        old = self.info(0)
        other = self.info(1)
        def run(i):
            try:
                self.w.call("edit_and_observe",rename(old,str(i),"change"+str(i)))
                return True
            except Rejected:
                return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            flags = list(pool.map(run,range(2)))
        self.assertEqual(sum(flags),1)
        self.assertEqual(other["layers"],self.info(1)["layers"])
        self.w.close()
        self.start()
        fresh = self.info(0)
        self.assertNotEqual(fresh["document"],old["document"])
        self.assertEqual(fresh["layers"][0]["name"],"change"+str(flags.index(True)))
        with self.assertRaises(Rejected):
            self.w.call("edit_and_observe",rename(old,"new","bad"))
        with self.assertRaises(Rejected):
            self.w.call("edit_and_observe",rename(fresh,str(flags.index(True)),"bad"))

    def test_torn_commit_and_tamper(self):
        before = self.info(0)
        with patch.object(self.w,"persist",side_effect=OSError("injected")),self.assertRaises(OSError):
            self.w.call("edit_and_observe",rename(before,"maybe","uncertain"))
        self.w.close()
        self.start()
        self.assertEqual(self.docs[0]["unresolved"],1)
        current = self.info(0)
        self.assertEqual(before["layers"],current["layers"])
        with self.assertRaises(Rejected):
            self.w.call("edit_and_observe",rename(current,"maybe","again"))
        filename = json.loads(self.w.db.execute("SELECT data FROM docs WHERE slot=0").fetchone()[0])["file"]
        self.w.close()
        (self.path/"doc-0"/"output"/filename).write_bytes(b"damaged")
        with self.assertRaises(Rejected):
            Workspace(CLI,self.path)

    def test_pause_across_restart(self):
        item = self.info(0)
        self.w.call("pause",dict(document=item["document"],revision=item["revision"],request="freeze"))
        self.w.close()
        self.start()
        self.assertTrue(self.docs[0]["paused"])
        d = self.docs[0]
        self.w.call("resume",dict(document=d["document"],revision=d["revision"],request="return"))
        self.assertEqual(self.info(0)["layers"],item["layers"])
