// Insert in the seeded particles.vert pass before projection.
vec2 orbit(vec4 seed,float age,float radius){
    float angle=6.2831853*seed.x+age*(2.+seed.y);
    return vec2(cos(angle),sin(angle))*radius*(.5+.5*seed.z);
}
