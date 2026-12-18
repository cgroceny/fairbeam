/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <boost/geometry.hpp>
#include <boost/geometry/geometries/geometries.hpp>
#include <boost/geometry/geometries/point_xy.hpp>
#include "orthogonal_volume_holes.h"
#include "experimental_ring_line_geometry.h"
#include <iostream>
#include <stdexcept>

namespace bg = boost::geometry;
namespace v = VolumeSurfaceGeometry;
namespace n = VolumeSurfaceNative;
using P = bg::model::d2::point_xy<double>;
using Poly = bg::model::polygon<P>;
using Multi = bg::model::multi_polygon<Poly>;

void check(bool value, const char* message)
{
    if (!value) throw std::runtime_error(message);
}

void near(double actual, double expected, const char* message)
{
    check(std::abs(actual - expected) < 1e-12, message);
}

int main()
{
    // Asymmetric frame and a detached copper component.
    Poly frame;
    bg::read_wkt("POLYGON((0 0,10 0,10 8,0 8,0 0),(2 1,6 1,6 5,2 5,2 1))", frame);
    bg::correct(frame);
    check(bg::is_valid(frame), "Frame is invalid");
    Multi projected{frame};
    Poly island;
    bg::read_wkt("POLYGON((12 1,13 1,13 2,12 2,12 1))", island);
    bg::correct(island);
    projected.push_back(island);
    const auto material = n::materialTriangles(frame);
    double area = 0, mx = 0, my = 0;
    for (const v::Triangle& triangle : material)
    {
        const std::vector<v::Point> patch(triangle.begin(), triangle.end());
        v::Point centroid{};
        const double da = v::areaCentroid(patch, centroid);
        check(da > 0, "Triangle weight is nonpositive");
        check(bg::within(P(centroid[0], centroid[1]), frame), "Triangle centroid is outside copper");
        area += da;
        mx += da * centroid[0];
        my += da * centroid[1];
    }
    near(area, 64, "Frame area");
    near(mx, 336, "Frame x moment");
    near(my, 272, "Frame y moment");
    near(RingLineGeometryNative::fraction(projected, 0, 3, -1, 11), .5, "Cross-hole x cut");
    near(RingLineGeometryNative::fraction(projected, 1, 4, 0, 8), .5, "Cross-hole y cut");
    near(RingLineGeometryNative::fraction(projected, 0, 1, 0, 10), 1, "Closed hole boundary");
    near(RingLineGeometryNative::fraction(projected, 0, 3, 2.5, 5.5), 0, "Hole interior");
    near(RingLineGeometryNative::fraction(projected, 0, 1.5, 0, 13), 7. / 13., "Separate material component");

    const std::vector<double> x{0, 1, 2, 3, 6, 8, 10};
    const std::vector<double> y{0, 1, 2, 4, 5, 6, 8};
    const std::vector<double> z{0, .25, .5};
    double outerWall = 0, innerWall = 0, cap = 0;
    const auto capPatch = [&](const v::Point3& point, const v::Point3& normal, double weight) {
        check(weight > 0, "Cap has invalid weight");
        check(bg::within(P(point[0], point[1]), frame), "Cap samples the hole");
        near(normal[2], point[2] == 0 ? -1 : 1, "Cap normal points into the conductor");
        cap += weight;
    };
    v::horizontalTriangles(material, 0, 2, x, y, capPatch, -1);
    v::horizontalTriangles(material, .5, 2, x, y, capPatch, 1);
    near(cap, 128, "Two-frame cap area");
    n::eachBoundaryRing(frame, [&](const auto& ring, bool hole) {
        auto points = v::cleanRing(n::ringCoordinates(ring));
        if (hole) std::reverse(points.begin(), points.end());
        v::sides(points, 0, .5, 2, x, y, z, [&](const v::Point3& p, const v::Point3& normal, double weight) {
            const P outside(p[0]+.01*normal[0], p[1]+.01*normal[1]);
            const P inside(p[0]-.01*normal[0], p[1]-.01*normal[1]);
            check(!bg::covered_by(outside, frame) && bg::within(inside, frame), "Side normal points into the conductor");
            if (hole) innerWall += weight;
            else outerWall += weight;
        });
    });
    near(outerWall, 18, "Outside perimeter area");
    near(innerWall, 8, "Hole perimeter area");

    Poly frameTwo;
    bg::read_wkt("POLYGON((0 0,10 0,10 8,0 8,0 0),(2 1,4 1,4 5,2 5,2 1),(5 1,6 1,6 5,5 5,5 1))", frameTwo);
    bg::correct(frameTwo);
    near(RingLineGeometryNative::fraction(Multi{frameTwo}, 0, 3, 0, 10), .7, "Multiple holes");
    double areaTwo = 0;
    for (const auto& t : n::materialTriangles(frameTwo)) areaTwo += v::cross(t[0], t[1], t[2]) / 2;
    near(areaTwo, 68, "Multiple-hole area");

    // A U-shaped slot has four interior crossings on a cut through its two arms.
    Poly slotted;
    bg::read_wkt("POLYGON((0 0,10 0,10 8,0 8,0 0),"
                 "(2 1,8 1,8 6,7 6,7 2,3 2,3 6,2 6,2 1))", slotted);
    bg::correct(slotted);
    check(bg::is_valid(slotted), "U-slot fixture is invalid");
    double slottedArea = 0;
    for (const auto& t : n::materialTriangles(slotted))
        slottedArea += v::cross(t[0], t[1], t[2]) / 2;
    near(slottedArea, 66, "U-slot area");
    const Multi u{slotted};
    near(RingLineGeometryNative::fraction(u, 0, 3, 0, 10), .8, "U-slot arms");
    near(RingLineGeometryNative::fraction(u, 0, 1.5, 0, 10), .4, "U-slot base");
    near(RingLineGeometryNative::fraction(u, 1, 5, 0, 8), .875, "U-slot tongue");

    Poly slanted;
    bg::read_wkt("POLYGON((0 0,10 0,10 8,0 8,0 0),(2 1,6 1,4 5,2 1))", slanted);
    bg::correct(slanted);
    bool rejected = false;
    try { n::materialTriangles(slanted); } catch (const std::runtime_error&) { rejected = true; }
    check(rejected, "Slanted hole accepted by orthogonal-only path");

    // No-hole components retain the non-orthogonal ear-clipped path.
    Poly simple;
    bg::read_wkt("POLYGON((1 0,2 3,0 4,1 0))", simple);
    bg::correct(simple);
    check(n::materialTriangles(simple) == v::triangulate(n::ringCoordinates(simple.outer())),
          "Unslotted geometry changed");
    std::cout << "Frame areas, first moments, cuts, normals, multiple holes, U-slot and scope tests passed\n";
}
