"""Native named-group and deterministic layer moves."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from engine import Session, pixels
from editor import Editor
from stdio import Rejected
import layer_tree


class TreeTests(unittest.TestCase):
    def test_ids_and_parent_order(self):
        rows=[{"id":1,"children":[{"id":2}]},{"id":3}]
        self.assertEqual(layer_tree.hierarchy(rows)[2][1:],((1,),0))
        with self.assertRaises(Rejected):
            layer_tree.hierarchy(rows+[{"id":1}])

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"),"requires native PhotoCraft")
    def test_engine_group_nested_selection_move_history_and_checkpoints(self):
        with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"],root,"serve") as e:
            app=Editor(e)
            reply=app.call("inspect_document",{})["content"]
            state=json.loads(reply[0]["text"])
            original=pixels(reply[1]).tobytes()
            base=state["layer"]
            i=0
            def edit(command,**params):
                nonlocal state,i
                i+=1
                args={k:state[k] for k in ("document","revision","layer")}
                out=app.call("edit_and_observe",dict(args,request=f"tree-{i}",command=command,params=params))["content"]
                state=json.loads(out[0]["text"])
                self.assertTrue(pixels(out[1]).tobytes()==original)
                return state["layer"]

            layer=edit("layer.new.layer",name="Review")
            group=edit("layer.new.group",name="Review")
            self.assertNotEqual(layer,group)
            edit("layer.select",layer=base)
            with self.assertRaises(Rejected):
                edit("layer.moveTo",target=group,position="into")
            edit("layer.select",layer=layer)
            edit("layer.moveTo",target=group,position="into")
            self.assertEqual(state["layers"][0]["children"][0]["id"],layer)
            edit("layer.select",layer=group)
            edit("layer.select",layer=layer)
            edit("layer.renameLayer",name="Nested work")
            self.assertEqual(state["layers"][0]["children"][0]["name"],"Nested work")
            with self.assertRaises(Rejected):
                edit("layer.moveTo",target=group,position="into")
            cp=app.call("create_checkpoint",{"document":state["document"],"revision":state["revision"],"request":"tree-cp"})
            token=json.loads(cp["content"][0]["text"])["checkpoint"]
            self.assertEqual(app.state()["activeLayer"],layer)
            edit("layer.moveTo",target=group,position="above")
            self.assertEqual([r["id"] for r in state["layers"]],[layer,group,base])
            edit("edit.undo")
            self.assertEqual(state["layers"][0]["children"][0]["id"],layer)
            restore=app.call("restore_checkpoint", {
                "document":state["document"],"revision":state["revision"],"request":"tree-restore",
                "checkpoint":token,
            })["content"]
            try:
                self.assertEqual(json.loads(restore[0]["text"])["layer"],layer)
                self.assertTrue(pixels(restore[1]).tobytes()==original)
            finally:
                app.engine.close()
