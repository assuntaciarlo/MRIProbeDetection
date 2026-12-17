from types import NoneType

import pyvista as pv
import numpy as np
from bvbabel import srf
import matplotlib
import traceback

class meshObj():

    def __init__(self, vertices=None, faces=None, filename=None, zflip=False):

        self.orig_mesh=None

        if filename is not None:
            if filename.endswith('.srf'):

                # load mesh from BV srf file
                try:
                    hdr, srf_data = srf.read_srf2(filename)
                except Exception as e:
                    traceback.print_exc()

                self.vertices = srf_data['vertices']
                self.vertex_normals = srf_data['vertex normals']
                self.faces = srf_data['faces']
                self.edges = self.compute_edges()
                self.vertex_neighbors = srf_data['vertex neighbors']
                self.face_normals = self.compute_face_and_vertex_normals()[0]
                self.center = [hdr['Mesh center X'],hdr['Mesh center Y'],hdr['Mesh center Z']]


                # invert z-coordinates for correct visualization in pyvista (conventions are different with respect to BV surfaces)
                # 1mm iso the framing cube dimensions are 256x256x256 (TO DO: read this info from the surface)
                if zflip:
                    self.vertices[:,2] = 2*self.center[2] - self.vertices[:,2]

                    # flip z axis for all normals
                    self.vertex_normals[:,2] = -self.vertex_normals[:,2]
                    self.face_normals[:,2] = -self.face_normals[:,2]


            else:
                raise Exception('File format not supported.')

        elif vertices is not None and faces is not None:
            self.vertices = vertices
            # need to check face indexing otherwise it will mess things up
            # check whether the face indices start from 0 or 1
            indexing = np.min(faces)
            self.faces = faces - indexing # face indexing needs to be 0-based
            self.edges = self.compute_edges()
            self.vertex_neighbors = self.get_vertex_neighbors()
            #self.faces = self.sort_face_vertices_clockwise(faces)
            self.face_normals, self.vertex_normals = self.compute_face_and_vertex_normals()
            self.center = np.mean(vertices,axis=0)

        else:
            raise Exception('Wrong input! Both vertices and faces data or a filename is needed.')

    def compute_face_and_vertex_normals(self):

        pv_mesh = self.get_pv_object()

        pv_mesh = pv_mesh.compute_normals(
            cell_normals=True,
            point_normals=True,
            auto_orient_normals=True,  # makes normals consistent across the whole closed surface
            flip_normals=True,  # flips the consistent result to point inward instead of outward
            consistent_normals=True,
        )

        """

        # NOTE: vertex normals calculation is slightly different from BV and VTK!!!
        norm = np.zeros(vertices.shape, dtype=vertices.dtype)

        # check if this is enough to have inward normals
        faces = faces[:, [0, 2, 1]]  # change winding (BV normals point inward). This in combination with the ordered cross product below seems to work with meshed from Scannivers
        # but need to check with other meshes

        tris = vertices[faces]

        # Calculate the normal for all the triangles, by taking the cross product of the vectors v0-v1, and v0-v2 in
        # each triangle. n is now an array of normals per triangle.
        n = np.cross(tris[::, 2] - tris[::, 0], tris[::, 1] - tris[::, 0])

        # compute angles at each face vertex to smooth the vertex normals
        a0 = []
        a1 = []
        a2 = []

        # TO DO: test1: smooth the vertex normals using the angles of different triangles to whom the vertex belong
        # a0 = math.atan2(np.dot(k, np.cross(N,z)), np.dot(N, z))
        # a1 = np.arccos(np.sum((tris[::, 0] - tris[::, 1])* (tris[::, 2] - tris[::, 1]), axis=1)/(np.linalg.norm(tris[::, 0] - tris[::, 1] ) * np.linalg.norm(tris[::, 2] - tris[::, 1])))
        # a2 = np.arccos(np.sum((tris[::, 0] - tris[::, 2])* (tris[::, 1] - tris[::, 2]), axis=1)/(np.linalg.norm(tris[::, 0] - tris[::, 2] ) * np.linalg.norm(tris[::, 1] - tris[::, 2])))

        # compute the centroid of the mesh to ensure internal consistency for the normals
        # they should all point towards the centroid
        '''
        #this thos not always work especially when using meshes from photogrammetry so I need to find another way to check the direction of the normal
        C = np.mean(vertices, axis=0)
        sign_n = []
        for i, tri in enumerate(tris[::,:]):
            s = np.sign((C - tri[0, :]).reshape(1, -1) @ n[i, :].reshape(-1, 1))[0]

            # NOTE: in case of a flat surface (e.g. for simulations  the cross pruduct might be exactly 0 and sign(0) = 0 in numpy)
            # this means that the centroid is laying of the face plane therefore I take the sign of the normal biggest value for consistency
            # otherwise I might have unwanted sign flips that might result in null
            # Tested only on simulated flat surfaces! added a print to warn the user if this happens with a close match
            # to check that it yields correct results.
            if s!=0:
                sign_n.append(s[0])
            else:
                sign_n.append(np.sign(n[i,:][np.argmax(abs(n[i, :]))]))
                print(f'Cross product was zero when trying to adjust face normal sign (face {i+1}) considering the mesh centroid.')

        n = n * np.array(sign_n)[:,None] # NOTE: this works only for certain numpy versions! Check!
        '''
        # Compute inward face normals
        face_norm = n/np.repeat(np.linalg.norm(n, axis=1)[:,None], 3, axis=1)

        # Multiple triangles would then contribute to every vertex
        vertex_norm = np.zeros(vertices.shape)
        vertex_norm[faces[:, 0]] += face_norm #np.repeat(a0[:,None], 3, axis=1)*n
        vertex_norm[faces[:, 1]] += face_norm #np.repeat(a1[:,None], 3, axis=1)*n
        vertex_norm[faces[:, 2]] += face_norm #np.repeat(a2[:,None], 3, axis=1)*n

        vertex_norm = vertex_norm / np.repeat(np.linalg.norm(vertex_norm, axis=1)[:,None], 3, axis=1)
        """
        return  pv_mesh.face_normals.__array__(), pv_mesh.point_normals.__array__()

    def compute_edges(self):
        # assuming to have all triangular faces
        edges = []
        for face in self.faces:
            edges.append(sorted(np.array([face[0], face[1]])))
            edges.append(sorted(np.array([face[0], face[2]])))
            edges.append(sorted(np.array([face[1], face[2]])))

        # find unique elements
        # or use set
        edges = np.unique(np.array(edges), axis=0)

        return edges

    def get_vertex_neighbors(self):

        # Initialize a dictionary to store neighbors
        vertex_neighbors = {i: set() for i in range(len(self.vertices))}

        # Iterate over the edges to find neighbors
        for edge in self.edges:
            v1, v2 = edge
            vertex_neighbors[v1].add(v2)
            vertex_neighbors[v2].add(v1)

        # Convert sets to sorted lists (optional, for easier reading)
        vertex_neighbors = {k: sorted(v) for k, v in vertex_neighbors.items()}

        # get the neighbors of each vertex
        all_vertex_neighbors = []
        for vertex, neighbors in vertex_neighbors.items():
            all_vertex_neighbors.append([len(neighbors)] + neighbors)

        return all_vertex_neighbors

    def get_pv_object(self):

        # check whether the face indices start from 0 or 1
        indexing = np.min(self.faces)
        faces = np.hstack((np.array([3] * self.faces.shape[0]).reshape(-1, 1), self.faces.astype(int) - indexing))
        pvmesh = pv.PolyData(self.vertices, np.vstack(faces))

        if hasattr(self, 'uv_coords'):
            if type(self.uv_coords) != type(None):
                pvmesh.active_texture_coordinates = self.uv_coords
        return pvmesh

    def compute_gaussian_curvature(self, flip_normals=False):

        # NOTE: for now we need to use pyvista functions to compute the curvature
        mesh = self.get_pv_object()

        if flip_normals:
            # flip face normals
            mesh.flip_normals()
            # recompute vertex normals
            mesh = mesh.compute_normals()

        # compute gaussian curvature
        gauss_curv = mesh.curvature(curv_type='gaussian')

        return gauss_curv

    def compute_mean_curvature(self, flip_normals=False):

        # check whether the face indices start from 0 or 1
        indexing = np.min(self.faces)
        faces = np.hstack((np.array([3] * self.faces.shape[0]).reshape(-1, 1), self.faces.astype(int) - indexing))
        mesh = pv.PolyData(self.vertices, np.vstack(faces))

        if flip_normals:
            # flip face normals of inward convention
            mesh.flip_normals()
            # recompute vertex normals
            mesh = mesh.compute_normals()

        # compute gaussian curvature
        mean_curv = mesh.curvature(curv_type='mean')

        return mean_curv

    def check_normals_orientation(self):

        # in case is needed implement a check on the vertices (of both faces and vertices) to understand if they have
        # inward or external orientation

        pass

    def upsample_mesh(self, factor=3):

        mesh = self.get_pv_object()
        mesh = mesh.subdivide(nsub=factor, subfilter='linear')

        self.orig_mesh = {'vertices': self.vertices,
                          'faces': self.faces,
                          'edges': self.edges,
                          'vertex_neighbors': self.vertex_neighbors,
                          'face_normals': self.face_normals,
                          'vertex_normals': self.vertex_normals,
                          'center': self.center}

        # recreate a new class object with the upsampled mesh to replace the current class parameters
        # TO DO: make it more elegant (eg, creating a new function to copy all the mesh parameters)
        new_mesh_obj = self.__class__(faces=mesh.regular_faces.__array__(), vertices=mesh.points.__array__())
        self.vertices = new_mesh_obj.vertices
        self.faces = new_mesh_obj.faces
        self.edges = new_mesh_obj.edges
        self.vertex_neighbors = new_mesh_obj.vertex_neighbors
        self.face_normals = new_mesh_obj.face_normals
        self.vertex_normals = new_mesh_obj.vertex_normals
        self.center = new_mesh_obj.center

    def restore_orig(self):

        self.vertices = self.orig_mesh["vertices"]
        self.faces = self.orig_mesh["faces"]
        self.edges = self.orig_mesh["edges"]
        self.vertex_neighbors = self.orig_mesh["vertex_neighbors"]
        self.face_normals = self.orig_mesh["face_normals"]
        self.vertex_normals = self.orig_mesh["vertex_normals"]
        self.center = self.orig_mesh["center"]

    def translate_center(self, new_center):

        self.vertices[:, 0] = self.vertices[:, 0] - (self.center[0] - new_center[0])
        self.vertices[:, 1] = self.vertices[:, 1] - (self.center[1] - new_center[1])
        self.vertices[:, 2] = self.vertices[:, 2] - (self.center[2] - new_center[2])

        self.center = new_center
    def export_srf(self, filename, zflip=False, vertex_colors=None):

        hdr, temp_srf_data = srf.create_srf()

        hdr['Nr vertices'] = len(self.vertices)
        hdr['Nr triangles'] = len(self.faces)
        hdr['Mesh center X'] = self.center[0]
        hdr['Mesh center Y'] = self.center[1]
        hdr['Mesh center Z'] = self.center[2]

        if zflip: # to match BV conventions

            self.orig_mesh = {'vertices': self.vertices.copy(),
                              'faces': self.faces,
                              'edges': self.edges,
                              'vertex_neighbors': self.vertex_neighbors,
                              'face_normals': self.face_normals.copy(),
                              'vertex_normals': self.vertex_normals.copy(),
                              'center': self.center}
            # flip zaxis before saving
            self.vertices[:, 2] = 2*self.center[2] - self.vertices[:, 2]

            # flip z axis for all normals
            self.vertex_normals[:, 2] = -self.vertex_normals[:, 2]
            self.face_normals[:, 2] = -self.face_normals[:, 2]

        temp_srf_data['vertices'] = self.vertices
        temp_srf_data['vertex normals'] = self.vertex_normals
        temp_srf_data['vertex neighbors'] = self.vertex_neighbors
        temp_srf_data['faces'] = self.faces
        temp_srf_data['Strip sequence'] = self.vertex_neighbors

        # bvbabel's write_srf requires per-vertex RGB colors (nr vertices, 3)
        if vertex_colors is None:
            vertex_colors = np.full((len(self.vertices), 3), 175, dtype=np.uint8)
        temp_srf_data['vertex colors'] = vertex_colors

        srf.write_srf(filename, hdr, temp_srf_data)

        if zflip: # to match BV conventions
            self.restore_orig()







